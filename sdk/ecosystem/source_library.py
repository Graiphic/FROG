"""Pinned document exports for local libraries.

This is package/reference I/O, not a FROG reader or a second signature/FIR
authority. A source-document export binds one manifest symbol to the document's
existing callable interface. The common Frontend must still admit that actual
interface and implementation. A host may request an exact native target and ABI
for an archive that pairs a compiled artifact with its public callable document.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
from typing import ClassVar
from urllib.parse import parse_qsl, quote, unquote, urlencode, urlsplit

from sdk.ecosystem.archive import MANIFEST_ENTRY, _payload_path, stage_archive
from sdk.ecosystem.contract import fail, read_document
from sdk.ecosystem.library_palette import read_palette
from sdk.ecosystem.library_resolution import LocalLibraryArchive, resolve_library_lock

PROFILE = "source-document@1"
TYPE_PROFILE = "type-definition@1"
COMPILED_PROFILE = "compiled-document@1"
MAX_SOURCE_BYTES = 8 * 1024 * 1024
_DIGEST = re.compile(r"[0-9a-f]{64}\Z")


@dataclass(frozen=True)
class SourceReference:
    profile: ClassVar[str] = PROFILE
    publisher: str
    package: str
    version: str
    export_id: str
    symbol: str
    origin: str
    manifest_sha256: str
    contract_sha256: str

    def encode(self):
        path = "/".join(quote(x, safe="") for x in
                        (self.publisher, self.package, self.version, self.export_id))
        query = urlencode((("profile", self.profile), ("symbol", self.symbol),
                           ("origin", self.origin), ("manifest", self.manifest_sha256),
                           ("contract", self.contract_sha256)))
        return "bfrog:///" + path + "?" + query


@dataclass(frozen=True)
class TypeReference(SourceReference):
    profile: ClassVar[str] = TYPE_PROFILE


@dataclass(frozen=True)
class CompiledReference(SourceReference):
    profile: ClassVar[str] = COMPILED_PROFILE


def parse_source_reference(value: str) -> SourceReference:
    return _parse_reference(value, SourceReference)


def parse_type_reference(value: str) -> TypeReference:
    return _parse_reference(value, TypeReference)


def _parse_reference(value, reference_class):
    if not isinstance(value, str):
        fail("library.reference_invalid", "/reference", "Expected a source library reference string.")
    try:
        length = len(value.encode("utf-8"))
    except UnicodeError:
        fail("library.reference_invalid", "/reference", "The source reference is not UTF-8 text.")
    if not value.startswith("bfrog:///") or length > 8192 or "\0" in value:
        fail("library.reference_invalid", "/reference", "Expected a bounded source library reference.")
    try:
        uri = urlsplit(value)
        parts = [unquote(x, errors="strict") for x in uri.path.removeprefix("/").split("/")]
        pairs = parse_qsl(uri.query, keep_blank_values=True, strict_parsing=True,
                         errors="strict", max_num_fields=5)
        query = dict(pairs)
    except (ValueError, UnicodeError):
        fail("library.reference_invalid", "/reference", "Malformed source library reference.")
    if uri.scheme != "bfrog" or uri.netloc or uri.fragment or len(parts) != 4 or any(not x for x in parts) or len(pairs) != len(query) or set(query) != {"profile", "symbol", "origin", "manifest", "contract"}:
        fail("library.reference_invalid", "/reference", "Unknown or ambiguous source reference fields.")
    if reference_class is SourceReference and query["profile"] == COMPILED_PROFILE:
        reference_class = CompiledReference
    if query["profile"] != reference_class.profile or not query["symbol"] or not 1 <= len(query["origin"]) <= 512 or not _DIGEST.fullmatch(query["manifest"]) or not _DIGEST.fullmatch(query["contract"]) or any(ord(c) < 32 or ord(c) == 127 for x in (*parts, query["symbol"], query["origin"]) for c in x):
        fail("library.reference_invalid", "/reference", "Unsupported profile or incomplete pinned export identity.")
    result = reference_class(*parts, query["symbol"], query["origin"], query["manifest"], query["contract"])
    if result.encode() != value:
        fail("library.reference_invalid", "/reference", "The source reference is not in its canonical encoded form.")
    return result


@dataclass(frozen=True)
class SourceExport:
    reference: SourceReference
    payload: str
    size: int


@dataclass(frozen=True)
class SourceSnapshot:
    reference: SourceReference
    payload: str
    sha256: str
    bytes: bytes


@dataclass(frozen=True)
class SourceLibraryCapture:
    directory: Path
    manifest: dict
    manifest_sha256: str
    origin: str
    lock: dict
    exports: tuple[SourceExport, ...]
    palettes: tuple[dict, ...] = ()
    types: tuple[dict, ...] = ()
    selected_target: dict | None = None

    def receipt(self):
        """Host capture metadata; not a semantic admission or trust decision."""
        return {"schema": "graiphic.manager.source_exports", "version": "0.1",
                "identity": self.manifest["identity"], "origin": self.origin,
                "manifest_sha256": self.manifest_sha256, "validated_manifest": self.manifest,
                "dependency_lock": self.lock,
                **({"selected_target": self.selected_target} if self.selected_target else {}),
                **({"palettes": list(self.palettes)} if self.palettes else {}),
                **({"types": list(self.types)} if self.types else {}),
                "exports": [{"id": x.reference.export_id, "symbol": x.reference.symbol,
                             "reference": x.reference.encode(), "payload": x.payload,
                             "source_sha256": x.reference.contract_sha256, "size": x.size}
                            for x in self.exports],
                "installed": False, "frontend_invoked": False, "execution_qualified": False}

    def _check_owner(self, wanted):
        identity = self.manifest["identity"]
        if (wanted.publisher, wanted.package, wanted.version) != (identity["publisher"], identity["package"], identity["version"]):
            fail("library.reference_identity", "/reference", "The selected package/version differs from the pinned reference.")
        if wanted.origin != self.origin:
            fail("library.origin_mismatch", "/reference/origin", "The selected local origin differs from the pinned reference.")
        if wanted.manifest_sha256 != self.manifest_sha256:
            fail("library.manifest_changed", "/reference/manifest", "Package bytes differ from the pinned manifest; no replacement is selected.")

    def type_reference(self, type_id: str) -> TypeReference:
        entry = next((t for t in self.types if t["id"] == type_id), None)
        if entry is None:
            fail("library.type_missing", "/reference/type", "No public Type Def with this identity belongs to this package.")
        identity = self.manifest["identity"]
        return TypeReference(identity["publisher"], identity["package"], identity["version"],
                             type_id, entry["symbol"], self.origin, self.manifest_sha256, entry["sha256"])

    def resolve_type(self, reference: str) -> SourceSnapshot:
        wanted = parse_type_reference(reference)
        self._check_owner(wanted)
        pinned = self.type_reference(wanted.export_id)
        entry = next(t for t in self.types if t["id"] == wanted.export_id)
        file = next(f for f in self.manifest["files"] if f["path"] == entry["payload"])
        return self._snapshot(wanted, SourceExport(pinned, file["path"], file["size"]))

    def resolve(self, reference: str) -> SourceSnapshot:
        wanted = parse_source_reference(reference)
        self._check_owner(wanted)
        export = next((x for x in self.exports if x.reference.export_id == wanted.export_id), None)
        if export is None:
            fail("library.export_missing", "/reference/export", "The declared export is absent from this exact package.")
        return self._snapshot(wanted, export)

    def _snapshot(self, wanted, export):
        if wanted.profile != export.reference.profile:
            fail("library.reference_profile", "/reference/profile", "The export requires its own document profile.")
        if wanted.symbol != export.reference.symbol:
            fail("library.symbol_mismatch", "/reference/symbol", "The declared symbol differs from the selected export.")
        if wanted.contract_sha256 != export.reference.contract_sha256:
            fail("library.contract_changed", "/reference/contract", "The document differs from the pinned contract.")
        # This is the verified codec's private staging directory. Recheck the
        # exact selected bytes before passing them to the common Frontend/host.
        with _payload_path(self.directory, export.payload).open("rb") as stream:
            data = stream.read(MAX_SOURCE_BYTES + 1)
        if len(data) != export.size or hashlib.sha256(data).hexdigest() != wanted.contract_sha256:
            fail("library.payload_changed", "/files", "The staged document changed after capture.")
        return SourceSnapshot(wanted, export.payload, wanted.contract_sha256, data)


@contextmanager
def capture_source_library(root: LocalLibraryArchive, staging_parent: Path,
                           candidates=(), *, phase="build", expected_lock=None, cancelled=None, target=None):
    if not 1 <= len(root.origin) <= 512 or any(ord(c) < 32 or ord(c) == 127 for c in root.origin):
        fail("library.origin", "/origin", "An explicit local origin is required.")
    with stage_archive(root.path, staging_parent, cancelled) as (directory, manifest):
        if manifest["profile"] != "library":
            fail("library.source_profile_unsupported", "/profile", "Expected a library package.")
        selected = select_library_target(manifest, target)
        digest = hashlib.sha256((directory / MANIFEST_ENTRY).read_bytes()).hexdigest()
        lock = resolve_library_lock(root, candidates, phase, expected=expected_lock, cancelled=cancelled)
        yield _capture_verified(directory, manifest, digest, root.origin, lock, selected)


def select_library_target(manifest, target):
    if manifest["content_mode"] == "source":
        return None
    if target is None:
        fail("library.source_profile_unsupported", "/content_mode", "Compiled or mixed libraries require an explicit host target and ABI.")
    for candidate in manifest.get("targets", []):
        if (candidate["id"], candidate["abi"]) == tuple(target):
            return candidate
    fail("library.target_incompatible", "/targets", "The library has no artifact for the requested host target and ABI.")


def _capture_verified(directory, manifest, digest, origin, lock, selected=None):
    if lock["root"]["manifest_sha256"] != digest:
        fail("library.capture_changed", "/archive", "The archive changed between staging and dependency resolution.")
    inventory = {x["path"]: x for x in manifest["files"]}
    identity = manifest["identity"]
    exports = []
    types = []
    palettes = []
    targets = {entry["id"]: entry["kind"] for entry in manifest["contributions"]}
    symbols = set()
    for index, entry in enumerate(manifest["contributions"]):
        pointer = f"/contributions/{index}"
        contract, payload = entry["contract"], entry["payload"]
        file = inventory[payload]
        if entry["kind"] == "palette":
            palette = read_palette(directory, entry, inventory, targets)
            palettes.append({"id": entry["id"], "descriptor": palette})
            continue
        if entry["kind"] == "type":
            if (contract["path"] != payload or file["role"] != "source" or not payload.lower().endswith(".ftype")
                    or file["size"] > MAX_SOURCE_BYTES):
                fail("library.type_contract", pointer, "Expected a source Type Def contract.")
            definition = read_document(directory / payload)
            if (not isinstance(definition, dict) or definition.get("format") != "frog.type_definition.draft"
                    or definition.get("id") != contract["symbol"]):
                fail("library.type_contract", pointer, "The type must match its declared identity.")
            types.append({"id": entry["id"], "symbol": contract["symbol"],
                          "payload": payload, "sha256": contract["sha256"]})
            continue
        reference_class = SourceReference
        if entry["kind"] == "export" and file["role"] == "artifact":
            if selected is None or payload != selected["artifact"]:
                fail("library.target_incompatible", pointer + "/payload", "The export does not identify the selected native artifact.")
            if inventory[contract["path"]]["role"] != "contract" or not contract["path"].lower().endswith(".frog"):
                fail("library.compiled_contract", pointer + "/contract", "A compiled document export requires an inventoried callable .frog contract.")
            payload = contract["path"]
            file = inventory[payload]
            reference_class = CompiledReference
        elif entry["kind"] != "export" or contract["path"] != payload or file["role"] != "source" or not payload.lower().endswith(".frog"):
            fail("library.source_profile_unsupported", pointer, "This source-document profile binds each export to its existing .frog interface and source; other contributions/API layouts remain unsupported.")
        if file["size"] > MAX_SOURCE_BYTES:
            fail("library.source_limit", pointer + "/payload", "The source exceeds the common Frontend source-byte budget.")
        if any(ord(c) < 32 or ord(c) == 127 for c in contract["symbol"]):
            fail("library.source_profile_unsupported", pointer + "/contract/symbol", "A local document symbol cannot contain control characters.")
        if contract["symbol"] in symbols:
            fail("library.symbol_ambiguous", pointer + "/contract/symbol", "A symbol cannot identify two document entries in one source library.")
        symbols.add(contract["symbol"])
        reference = reference_class(identity["publisher"], identity["package"], identity["version"],
                                    entry["id"], contract["symbol"], origin, digest, contract["sha256"])
        exports.append(SourceExport(reference, payload, file["size"]))
    if not exports and not types:
        fail("library.export_missing", "/contributions", "A source library needs a public callable or type.")
    if selected and not any(e.reference.profile == COMPILED_PROFILE for e in exports):
        fail("library.compiled_contract", "/contributions", "No callable document binds the selected native artifact.")
    return SourceLibraryCapture(directory, manifest, digest, origin, lock, tuple(exports), tuple(palettes), tuple(types), selected)
