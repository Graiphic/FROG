"""Publish captured project-library members in a FROG Package."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile

from sdk.ecosystem.archive import build_archive
from sdk.ecosystem.contract import ContractError, matches_profile_suffix
from sdk.ecosystem.library_resolution import LocalLibraryArchive
from sdk.ecosystem.source_library_closure import capture_installation


def build_project_package(plan, publisher, license_file, expression, output, *, candidates=()):
    files = plan["files"]
    if not files or len(files) > 4094:
        raise ValueError("Invalid project library inventory.")
    paths = [Path(file["file"]).resolve(strict=True) for file in files]
    common = Path(os.path.commonpath([path.parent for path in paths]))
    output = output.absolute()
    if not matches_profile_suffix("library", output.suffix) or not expression.strip():
        raise ValueError("Choose a .frp destination and specify the distribution license.")
    with tempfile.TemporaryDirectory(prefix="frog-library-payload-") as work:
        root = Path(work)
        inventory, exports = [], []
        total_bytes = 0
        payload_limit = int(plan["payload_limit"])

        def copy_entry(path, relative, role, expected=None):
            nonlocal total_bytes
            dest = root / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            digest = hashlib.sha256()
            size = 0
            with path.open("rb") as src, dest.open("xb") as target:
                while block := src.read(1024 * 1024):
                    size += len(block)
                    total_bytes += len(block)
                    if total_bytes > payload_limit:
                        raise ValueError("The package exceeds the Studio installation size limit.")
                    if size > 64 * 1024 * 1024:
                        raise ValueError(f"Oversized library file: {path.name}")
                    target.write(block)
                    digest.update(block)
            sha = digest.hexdigest()
            if expected is not None and sha != expected:
                raise ValueError(f"Library file changed during package preparation: {path.name}")
            inventory.append({"path": relative, "role": role, "size": size, "sha256": sha})
            return sha

        for path, file in zip(paths, files):
            relative = "src/" + path.relative_to(common).as_posix()
            sha = copy_entry(path, relative, file["role"], file["sha256"])
            if "export_id" in file:
                identifier = file["export_id"]
                exports.append({"id": identifier, "kind": "export", "payload": relative,
                                "contract": {"path": relative, "sha256": sha, "symbol": identifier}})
            elif "type_id" in file:
                exports.append({"id": file["type_id"], "kind": "type", "payload": relative,
                                "contract": {"path": relative, "sha256": sha, "symbol": file["target_id"]}})
            elif "palette_id" in file:
                identifier = file["palette_id"]
                exports.append({"id": identifier, "kind": "palette", "payload": relative,
                                "contract": {"path": relative, "sha256": sha, "symbol": identifier}})
        copy_entry(license_file, "LICENSE", "license")
        manifest = {"schema": "graiphic.distribution", "format_version": "0.1", "profile": "library",
                    "identity": {"publisher": publisher, "package": "lib." + plan["package"], "version": plan["version"]},
                    "content_mode": "source", "files": sorted(inventory, key=lambda x: x["path"]),
                    "contributions": sorted(exports, key=lambda x: x["id"]),
                    "dependencies": plan.get("dependencies", []),
                    "license": {"expression": expression, "path": "LICENSE"}, "required_rights": ["build"]}
        return publish_project_manifest(manifest, root, output, candidates=candidates)


def publish_project_manifest(manifest, root, output, *, candidates=(), target=None):
    """Validate both phase closures before publishing the immutable package."""
    if not matches_profile_suffix("library", output.suffix):
        raise ValueError("Expected a FROG Package destination.")
    descriptor = root / "manifest.json"
    descriptor.write_text(json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix=".frog-library-", dir=output.parent) as publication:
        staged = Path(publication) / ("library" + output.suffix.lower())
        build_archive(descriptor, root, staged)
        with capture_installation(LocalLibraryArchive(staged, "local:studio"), candidates, root, target=target) as (bundle, digest, group):
            root_member = bundle / "members/0" if group else bundle
            checked = json.loads((root_member / "source-library-capture.json").read_bytes())
            receipt = {"success": True, "manifest_sha256": digest, "exports": len(checked["exports"])}
        # Publish only the already verified archive. An existing pinned release is immutable.
        if os.name == "nt":
            # Windows rename fails if the destination exists, including on volumes
            # that support atomic rename but do not support hard links.
            staged.rename(output)
        else:
            os.link(staged, output)
        return receipt


def command(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--publisher", required=True)
    parser.add_argument("--license-file", type=Path, required=True)
    parser.add_argument("--license-expression", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--candidate", metavar=("ORIGIN", "FILE"), action="append", nargs=2, default=[])
    args = parser.parse_args(argv)
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
        candidates = [LocalLibraryArchive(Path(file), origin) for origin, file in args.candidate]
        result = build_project_package(plan, args.publisher, args.license_file, args.license_expression,
                                       args.output, candidates=candidates)
        print(json.dumps(result))
        return 0
    except ContractError as error:
        parser.exit(2, f"{error.code} ({error.path}): {error.message}\n")
    except Exception as error:
        parser.exit(2, f"{error}\n")
