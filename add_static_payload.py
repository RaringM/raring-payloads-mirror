"""Add or update a static payload: a binary with no public release to track.

The file is copied into static/ (committed to git) and the catalog entry is
marked "static": true. The update workflow uploads it to the mirror release
and the stale-asset cleanup removes the previous version's file.

Example:
  python3 add_static_payload.py ~/Downloads/kstuff.elf \\
      --name kstuff-lite-dr-fpkg --version v1.13-test8-fast \\
      --description "..." --category "System & Jailbreak" --icon @drakmor
"""
import argparse
import os
import shutil
from datetime import date

from catalog import load_catalog, save_catalog, assign_icon
from update_payloads import (
    BASE_URL, STATIC_DIR, calculate_checksum, reorder_item, update_readme,
)


def main():
    parser = argparse.ArgumentParser(description="Add or update a manually maintained payload.")
    parser.add_argument("file", help="Path to the .elf/.bin to publish")
    parser.add_argument("--name", required=True, help="Payload name (stable across versions)")
    parser.add_argument("--version", required=True, help="Version string, e.g. v1.13")
    parser.add_argument("--description", help="Description (kept from the existing entry if omitted)")
    parser.add_argument("--category", help="Category (kept from the existing entry if omitted)")
    parser.add_argument("--author", help="Author shown in Payload Manager")
    parser.add_argument("--date", default=date.today().isoformat(), help="Release date (YYYY-MM-DD), default today")
    parser.add_argument("--icon", help="Icon URL, file path or @github-user (needs Pillow)")
    args = parser.parse_args()

    if not os.path.isfile(args.file):
        parser.error(f"{args.file} not found")
    ext = args.file.rsplit(".", 1)[1] if "." in os.path.basename(args.file) else "elf"
    filename = f"{args.name}_{args.version}.{ext}"

    payloads = load_catalog()
    item = next((p for p in payloads if p.get("name") == args.name), None)
    if item and not item.get("static"):
        parser.error(f"'{args.name}' is a release-tracked payload, not a static one")
    if item is None:
        item = {"name": args.name, "static": True}
        payloads.append(item)

    os.makedirs(STATIC_DIR, exist_ok=True)
    old = item.get("filename")
    target = os.path.join(STATIC_DIR, filename)
    shutil.copyfile(args.file, target)
    if old and old != filename and os.path.exists(os.path.join(STATIC_DIR, old)):
        os.remove(os.path.join(STATIC_DIR, old))
        print(f"Removed previous static file {old}")

    item.update({
        "filename": filename,
        "url": f"{BASE_URL}/{filename}",
        "version": args.version,
        "last_update": args.date,
        "checksum": calculate_checksum(target),
        "static": True,
    })
    if args.description is not None:
        item["description"] = args.description
    if args.category is not None:
        item["category"] = args.category
    if args.author is not None:
        item["author"] = args.author
    item.setdefault("description", "")
    item.setdefault("category", "Uncategorized")

    if args.icon:
        from icon_utils import convert_image_to_data_uri
        assign_icon(item, convert_image_to_data_uri(args.icon))

    payloads.sort(key=lambda x: x.get("last_update", ""), reverse=True)
    save_catalog([reorder_item(p) for p in payloads])
    update_readme()
    print(f"Saved {args.name} {args.version} -> {target}")
    print("Commit static/ and the catalog files; the next workflow run uploads it.")


if __name__ == "__main__":
    main()
