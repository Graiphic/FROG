"""Verify presentation entries against the package's public contributions."""
from pathlib import PurePosixPath

from sdk.ecosystem.contract import fail, read_document, safe_path


def read_palette(directory, contribution, inventory, targets):
    payload = contribution["payload"]
    pointer = "/contributions/" + contribution["id"]
    contract = contribution["contract"]
    if (inventory[payload]["role"] != "contract" or contract["path"] != payload
            or contract["symbol"] != contribution["id"]):
        fail("library.palette_contract", pointer, "The palette must identify its own inventoried descriptor.")
    palette = read_document(directory / payload)
    if not isinstance(palette, dict) or set(palette) != {"format", "format_version", "name", "surface", "items"}:
        fail("library.palette_format", pointer, "Invalid palette descriptor.")
    if (palette["format"] != "frog.library.palette" or type(palette["format_version"]) is not int
            or palette["format_version"] != 1 or palette["surface"] not in ("diagram", "front_panel")):
        fail("library.palette_format", pointer, "Unsupported library palette or surface.")

    def valid_name(name):
        return (isinstance(name, str) and 0 < len(name) <= 256 and bool(name.strip()) and
                all(ord(c) >= 32 and ord(c) != 127 for c in name))

    if not valid_name(palette["name"]):
        fail("library.palette_name", pointer, "A palette needs a display name.")
    count = 0

    def verify(items, path, depth):
        nonlocal count
        if not isinstance(items, list) or depth > 16:
            fail("library.palette_tree", path, "Expected a bounded ordered list of palette items.")
        for index, item in enumerate(items):
            entry = path + "/" + str(index)
            count += 1
            if count > 4096:
                fail("library.palette_tree", entry, "Too many palette items.")
            if not isinstance(item, dict) or not valid_name(item.get("name")):
                fail("library.palette_name", entry, "Each folder or entry needs a display name.")
            keys = set(item) - {"name", "icon"}
            if "icon" in item:
                icon = item["icon"]
                if not isinstance(icon, str):
                    fail("library.palette_icon", entry, "Expected a relative icon path.")
                safe_path(icon, entry + "/icon")
                asset = (PurePosixPath(payload).parent / icon).as_posix()
                if inventory.get(asset, {}).get("role") != "asset":
                    fail("library.palette_icon", entry, "The palette icon must be an inventoried asset.")
            if keys == {"items"}:
                verify(item["items"], entry + "/items", depth + 1)
            elif keys == {"target"}:
                target = item["target"]
                expected = "export" if palette["surface"] == "diagram" else "type"
                if not isinstance(target, str) or targets.get(target) != expected:
                    fail("library.palette_target", entry, "The target is not a public contribution for this surface.")
            else:
                fail("library.palette_tree", entry, "Expected a folder or a contribution reference.")

    verify(palette["items"], pointer + "/items", 0)
    return palette
