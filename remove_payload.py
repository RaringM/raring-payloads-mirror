"""Remove one or more payloads from the mirror.

Drops the catalog entries (payloads.json and payloads_v2.json), prunes icons
nothing references any more, regenerates the README table and deletes the
static/ binary of static payloads. After you commit and push, the workflow's
stale-asset cleanup records the final download counts in download_stats.json
and deletes the files from the mirror release.

Names are matched case-insensitively. Every name must match, or nothing is
changed.

Examples:
  python3 remove_payload.py                     # list payload names
  python3 remove_payload.py nexHEN kstuff-ng    # remove two payloads
  python3 remove_payload.py nexHEN --dry-run    # show what would happen
"""
import argparse
import os
import sys

from catalog import load_catalog, save_catalog, prune_icons
from update_payloads import STATIC_DIR, update_readme


def list_payloads(payloads):
    if not payloads:
        print("The catalog is empty.")
        return
    width = max(len(p.get("name", "")) for p in payloads)
    for p in payloads:
        kind = "static" if p.get("static") else "tracked"
        print(f"  {p.get('name', ''):<{width}}  {p.get('version', ''):<20} {kind}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Remove payloads from the mirror catalog.")
    parser.add_argument("names", nargs="*", help="Payload names to remove (omit to list them)")
    parser.add_argument("-n", "--dry-run", action="store_true", help="Show what would be removed and change nothing")
    args = parser.parse_args(argv)

    payloads = load_catalog()
    if not args.names:
        list_payloads(payloads)
        return 0

    by_name = {p.get("name", "").lower(): p for p in payloads}
    missing = [n for n in args.names if n.lower() not in by_name]
    if missing:
        print(f"Not in the catalog: {', '.join(missing)}", file=sys.stderr)
        print("Available payloads:", file=sys.stderr)
        list_payloads(payloads)
        return 1

    doomed = {id(by_name[n.lower()]): by_name[n.lower()] for n in args.names}.values()
    static_files = []
    for p in doomed:
        line = f"  {p['name']} {p.get('version', '')}"
        filename = p.get("filename")
        if p.get("static") and filename:
            path = os.path.join(STATIC_DIR, filename)
            if os.path.isfile(path):
                static_files.append(path)
                line += f" (deletes {path})"
        print(line)

    if args.dry_run:
        print("Dry run: nothing changed.")
        return 0

    kept = [p for p in payloads if all(p is not d for d in doomed)]
    save_catalog(kept)
    prune_icons(kept)
    for path in static_files:
        os.remove(path)
    if kept:
        update_readme()
    else:
        print("Catalog is now empty; update the README table by hand.")

    print(f"Removed {len(payloads) - len(kept)} payload(s).")
    print("Commit and push; the workflow then deletes the release assets and records their download stats:")
    print("  git add -A && git commit -m \"Remove <payloads>\" && git push")
    return 0


if __name__ == "__main__":
    sys.exit(main())
