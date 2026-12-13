"""Prepare the complete verified source-library input to one native transaction."""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import tempfile

from sdk.ecosystem.archive import MANIFEST_ENTRY, stage_archive
from sdk.ecosystem.contract import fail
from sdk.ecosystem.library_resolution import PHASES, index_library_archives, resolve_indexed_lock
from sdk.ecosystem.source_library import _capture_verified, select_library_target


_RECEIPT = "source-library-capture.json"
# Existing native resource transaction limits, including closure metadata.
_FILES = 1024
_BYTES = 256 * 1024 * 1024
_METADATA_BYTES = 1024 * 1024


def _key(pin):
    identity = pin["identity"]
    return identity["publisher"], identity["package"], identity["version"], pin["origin"]


def _write_metadata(file, value):
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")
    if len(encoded) > _METADATA_BYTES:
        fail("library.install.metadata_limit", "/files", "Closure metadata exceeds native intake limits.")
    with file.open("xb") as stream:
        stream.write(encoded)
    return len(encoded)


@contextmanager
def capture_installation(root, candidates, staging_parent, *, phases=("build", "run"), cancelled=None, target=None):
    """Yield (directory, manifest digest, is_closure) only after all inputs validate.

    An independent package keeps the released single-package hand-off.
    For a graph, publish a private directory containing the union of the phase
    closures. Unselected cache entries never become installation inputs.
    """
    selected_phases = set(phases)
    if not selected_phases or selected_phases.difference(PHASES):
        fail("library.phase", "/phase", "Choose at least one supported consumption phase.")
    root_key, cache = index_library_archives(root, candidates, cancelled=cancelled)
    locks = {}
    member_phases = {}
    for phase in PHASES:
        if phase in selected_phases:
            lock = resolve_indexed_lock(root_key, cache, phase, cancelled=cancelled)
            locks[phase] = lock
            for pin in [lock["root"], *lock["dependencies"]]:
                member_phases.setdefault(_key(pin), phase)
    is_closure = bool(cache[root_key][0]["dependencies"])
    keys = [root_key, *sorted(member_phases.keys() - {root_key})]
    sizes, file_count = 0, int(is_closure)
    for key in keys:
        manifest, _, archive = cache[key]
        select_library_target(manifest, target)
        if any(ord(c) < 32 or ord(c) == 127 for c in archive.origin):
            fail("library.origin", "/origin", "The local origin contains a control character.")
        for entry in manifest["files"]:
            if entry["path"].casefold() == _RECEIPT:
                fail("library.install.reserved_path", "/files", "A member occupies the host capture metadata path.")
            sizes += entry["size"]
        file_count += len(manifest["files"]) + 2
    if sizes > _BYTES or file_count > _FILES:
        fail("library.install.inventory_limit", "/files", "The closure exceeds the native transaction budget.")

    with tempfile.TemporaryDirectory(prefix="frog-libraries-", dir=staging_parent) as scratch:
        bundle = Path(scratch).resolve(strict=True)
        members = bundle / "members"
        members.mkdir()
        entries = []
        for index, key in enumerate(keys):
            _, pin, archive = cache[key]
            phase = member_phases[key]
            local_lock = locks[phase] if key == root_key else resolve_indexed_lock(key, cache, phase, cancelled=cancelled)
            with stage_archive(archive.path, members, cancelled) as (staged, actual):
                manifest_file = staged / MANIFEST_ENTRY
                digest = hashlib.sha256(manifest_file.read_bytes()).hexdigest()
                capture = _capture_verified(staged, actual, digest, archive.origin, local_lock, select_library_target(actual, target))
                sizes += manifest_file.stat().st_size + _write_metadata(staged / _RECEIPT, capture.receipt())
                if sizes > _BYTES:
                    fail("library.install.inventory_limit", "/files", "Capture metadata exceeds the transaction budget.")
                destination = members / str(index)
                if staged.resolve(strict=True).parent != members or destination.parent != members:
                    fail("library.install.path_invalid", "/files", "Member staging escaped the private bundle.")
                staged.rename(destination)
                entries.append({"directory": "members/" + str(index), "pin": pin})
        if is_closure:
            descriptor = {"schema": "graiphic.library.source_closure", "version": "0.1",
                          "root": cache[root_key][1], "phases": locks, "members": entries}
            if sizes + _write_metadata(bundle / "closure.json", descriptor) > _BYTES:
                fail("library.install.inventory_limit", "/files", "Closure metadata exceeds the transaction budget.")
        if cancelled is not None and cancelled():
            fail("library.cancelled", "/dependencies", "Installation was cancelled before native activation.")
        yield bundle if is_closure else members/"0", cache[root_key][1]["manifest_sha256"], is_closure
