import json
import re
import urllib.request
import os
import zipfile
import tempfile
import shutil
from catalog import load_catalog, save_catalog, assign_icon
from update_payloads import (
    BASE_URL, PAYLOADS_DIR, JSON_FILE, get_latest_release, select_asset,
    get_repo_info, download_file, calculate_checksum, reorder_item, update_readme,
)

# The official mirror. Payloads already published there are skipped here so
# Payload Manager users with both sources don't see duplicates.
OFFICIAL_CATALOG_URL = "https://raw.githubusercontent.com/itsPLK/ps5-payloads-mirror/main/payloads.json"


def repo_key(url):
    domain, owner, repo = get_repo_info(url or "")
    if not owner:
        return None
    return f"{domain}/{owner}/{repo}".lower()


def find_in_official_mirror(source_url):
    """Return the official mirror entry with the same source repo, if any."""
    try:
        req = urllib.request.Request(OFFICIAL_CATALOG_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as response:
            official = json.loads(response.read().decode("utf-8"))
    except Exception as e:
        print(f"  Warning: could not fetch the official mirror catalog ({e}); skipping duplicate check.")
        return None
    if isinstance(official, dict):
        official = official.get("payloads", [])
    key = repo_key(source_url)
    for entry in official:
        if repo_key(entry.get("source")) == key:
            return entry
    return None


def suggest_asset_pattern(selected, candidates):
    """A regex matching only the selected asset, from its ending (e.g. 'PS5\\.elf$')."""
    others = [a["name"] for a in candidates if a["name"] != selected]
    parts = re.split(r"[-_. ]", selected)
    for count in range(1, len(parts) + 1):
        tail = selected[-len("-".join(parts[-count:])):]
        pattern = re.escape(tail) + "$"
        if not any(re.search(pattern, o, re.IGNORECASE) for o in others):
            return pattern
    return None


def fetch_latest_release(domain, owner, repo):
    """Return (release, is_prerelease). Falls back to pre-releases when the
    repo has no stable release yet."""
    stable = get_latest_release(domain, owner, repo)
    if stable:
        return stable, False
    print("  No stable release found; checking pre-releases...")
    pre = get_latest_release(domain, owner, repo, include_prerelease=True)
    if not pre:
        raise RuntimeError("no releases found")
    return pre, True


def prompt_icon(source_url):
    """Ask for an icon, offering the same suggestion set_icon.py uses."""
    from set_icon import get_suggested_icon
    suggestion = get_suggested_icon({"source": source_url})
    prompt = "Icon URL, file path, or @owner (optional"
    if suggestion:
        prompt += f", Enter for suggested: {suggestion}, '-' to skip"
    else:
        prompt += ", Enter to skip"
    icon_input = input(prompt + "): ").strip()
    if icon_input == "-":
        return None
    if not icon_input:
        icon_input = suggestion
    if not icon_input:
        return None
    try:
        from icon_utils import convert_image_to_data_uri
        print(f"  Processing icon from {icon_input}...")
        data_uri = convert_image_to_data_uri(icon_input)
        print(f"  Icon processed successfully ({len(data_uri)} chars).")
        return data_uri
    except Exception as e:
        print(f"  Warning: Failed to process icon ({e}). Skipping icon.")
        return None


def add_payload():
    print("Add New PS5 Payload (Auto-download)")
    print("-" * 20)

    url = input("Release or download URL: ").strip()
    if not url:
        print("Error: URL is required.")
        return

    domain, owner, repo = get_repo_info(url)
    if not owner:
        print("Error: Could not parse Git domain/owner/repo from URL.")
        return

    source_url = f"https://{domain}/{owner}/{repo}/releases"
    payloads = load_catalog()
    if any(repo_key(p.get("source")) == repo_key(source_url) for p in payloads):
        print(f"Error: A payload from {source_url} already exists in {JSON_FILE}.")
        return

    official = find_in_official_mirror(source_url)
    if official:
        print(f"Error: {official.get('name')} is already on the official mirror "
              f"(itsPLK/ps5-payloads-mirror); not adding a duplicate.")
        return

    description = input("Description (optional): ").strip()

    existing_categories = sorted({p["category"] for p in payloads
                                  if p.get("category") and p["category"] != "Uncategorized"})
    if not existing_categories:
        existing_categories = ["System & Jailbreak", "Networking & Servers", "Loaders", "Utilities & Tools"]

    print("\nAvailable Categories:")
    for i, cat in enumerate(existing_categories, 1):
        print(f"{i}. {cat}")
    print("0. Add new category")

    cat_choice = input("Select a category number (or press Enter for Uncategorized): ").strip()
    category = "Uncategorized"
    if cat_choice.isdigit():
        idx = int(cat_choice)
        if idx == 0:
            category = input("Enter new category name: ").strip() or "Uncategorized"
        elif 1 <= idx <= len(existing_categories):
            category = existing_categories[idx - 1]

    icon_data_uri = prompt_icon(source_url)

    print(f"\nFetching latest release info for {owner}/{repo} on {domain}...")
    try:
        release, is_prerelease = fetch_latest_release(domain, owner, repo)
    except Exception as e:
        print(f"Error fetching release info: {e}")
        return

    assets = release.get("assets", [])
    candidates = [a for a in assets if a["name"].lower().endswith((".elf", ".bin", ".zip"))]

    filename_match = re.search(r"/([^/]+\.(elf|bin|zip))$", url)
    original_filename = filename_match.group(1) if filename_match else None

    selected_asset = None
    if original_filename:
        selected_asset = next((a for a in assets if a["name"] == original_filename), None)
    if not selected_asset:
        # Same ranking as the updater: prefers PS5 builds over PS4 ones.
        selected_asset = (select_asset(candidates, repo)
                          or next((a for a in candidates if a["name"].endswith(".zip")), None))
    if not selected_asset:
        print("Error: Could not find a suitable .elf, .bin or .zip asset in the latest release.")
        return

    # With several candidate assets, the updater needs a pattern to keep
    # picking the same one in future releases.
    asset_pattern = None
    if len(candidates) > 1:
        print(f"  Release has multiple candidate assets: {', '.join(a['name'] for a in candidates)}")
        print(f"  Selected: {selected_asset['name']}")
        suggested = suggest_asset_pattern(selected_asset["name"], candidates)
        hint = f"Enter for suggested: {suggested}, '-' to skip" if suggested else "Enter to skip"
        answer = input(f"  Regex to always select this asset in future releases ({hint}): ").strip()
        asset_pattern = None if answer == "-" else (answer or suggested)
        if asset_pattern and not re.search(asset_pattern, selected_asset["name"], re.IGNORECASE):
            print("Error: asset_pattern does not match the selected asset.")
            return

    gh_url = selected_asset["browser_download_url"]
    new_version = release["tag_name"]
    is_zip = selected_asset["name"].endswith(".zip")

    if is_zip:
        ext = "elf"  # Default for zip extraction
    else:
        ext = selected_asset["name"].rsplit('.', 1)[1] if '.' in selected_asset["name"] else "bin"

    # Format: repo_name_version.ext
    filename = f"{repo}_{new_version}.{ext}"
    filepath = os.path.join(PAYLOADS_DIR, filename)
    os.makedirs(PAYLOADS_DIR, exist_ok=True)

    extract_file = None
    if is_zip:
        print(f"  Detected ZIP archive: {selected_asset['name']}")
        with tempfile.NamedTemporaryFile(delete=False) as tmp_file:
            tmp_path = tmp_file.name
        print("  Downloading zip to temporary file...")
        try:
            req = urllib.request.Request(gh_url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req) as response:
                with open(tmp_path, 'wb') as f:
                    f.write(response.read())

            with zipfile.ZipFile(tmp_path, 'r') as z:
                elf_files = [f for f in z.namelist() if f.lower().endswith('.elf')]
                print(f"  Files inside zip: {', '.join(z.namelist())}")

                extract_file = input(f"  Path inside zip to extract the .elf (found: {', '.join(elf_files)}): ").strip()
                if not extract_file:
                    if len(elf_files) == 1:
                        extract_file = elf_files[0]
                        print(f"  Auto-selecting: {extract_file}")
                    elif len(elf_files) > 1:
                        print("  Error: Multiple .elf files found in zip, please specify one.")
                        return
                    else:
                        print("  Error: No .elf files found in zip.")
                        return

                print(f"  Extracting {extract_file} to {filename}...")
                with z.open(extract_file) as source, open(filepath, 'wb') as target:
                    shutil.copyfileobj(source, target)
            success = True
        except Exception as e:
            print(f"  Error processing zip: {e}")
            return
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
    else:
        success = download_file(gh_url, filename)

    if not success:
        print("\nFailed to download the payload.")
        return

    new_item = {
        "name": repo,
        "filename": filename,
        "url": f"{BASE_URL}/{filename}",
        "source": source_url,
        "source_direct": gh_url,
        "description": description,
        "last_update": release["published_at"][:10],
        "version": new_version,
        "category": category,
        "checksum": calculate_checksum(filepath),
    }
    if asset_pattern:
        new_item["asset_pattern"] = asset_pattern
    if is_prerelease:
        new_item["prerelease"] = True
    if extract_file:
        new_item["extract_file"] = extract_file
    if icon_data_uri:
        # Publishes icons.json before the catalog references the key.
        assign_icon(new_item, icon_data_uri)

    payloads.append(new_item)
    payloads.sort(key=lambda x: x.get("last_update", ""), reverse=True)
    save_catalog([reorder_item(p) for p in payloads])

    print(f"\nSuccessfully added and downloaded {repo} to {JSON_FILE}")
    update_readme()


if __name__ == "__main__":
    add_payload()
