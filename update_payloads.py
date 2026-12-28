import json
import re
import hashlib
import urllib.request
import urllib.parse
import urllib.error
import uuid
import sys
import os
import zipfile
import tempfile
import shutil
from datetime import datetime
from catalog import load_catalog, save_catalog, prune_icons

JSON_FILE = "payloads.json"
PAYLOADS_DIR = "payloads"
STATIC_DIR = "static"
STATS_FILE = "download_stats.json"

# Mirror configuration. The runner's server URL may be an internal or
# legacy hostname, so keep the canonical public URL separate from API access.
SERVER_URL = os.environ.get("GITHUB_SERVER_URL", "https://git.richey.dev").rstrip("/")
IS_GITHUB = SERVER_URL == "https://github.com"
DEFAULT_API = "https://api.github.com" if IS_GITHUB else f"{SERVER_URL}/api/v1"
API_URL = os.environ.get("GITHUB_API_URL", DEFAULT_API).rstrip("/")
PUBLIC_SERVER_URL = os.environ.get("MIRROR_PUBLIC_URL", SERVER_URL).rstrip("/")
OWNER, REPO = os.environ.get("GITHUB_REPOSITORY", "miles/raring-payloads-mirror").split("/", 1)
TOKEN = os.environ.get("GITHUB_TOKEN")
if not IS_GITHUB:
    TOKEN = os.environ.get("FORGEJO_TOKEN") or TOKEN
MIRROR_TAG = "payloads-mirror"
BASE_URL = f"{PUBLIC_SERVER_URL}/{OWNER}/{REPO}/releases/download/{MIRROR_TAG}"
USER_AGENT = "ps5-payloads-mirror-bot"

# Optional token to raise GitHub's 60/hr anonymous API limit for upstream reads.
GH_UPSTREAM_TOKEN = os.environ.get("GH_UPSTREAM_TOKEN")


def get_repo_info(url):
    # Extract domain, owner and repo from various Git URL formats
    match = re.search(r"https?://([^/]+)/([^/]+)/([^/]+)", url)
    if match:
        domain = match.group(1)
        owner = match.group(2)
        repo = match.group(3).rstrip('/')
        if repo.endswith('.git'):
            repo = repo[:-4]
        if repo == 'releases':
            parts = url.split('/')
            try:
                idx = parts.index(domain)
                owner = parts[idx+1]
                repo = parts[idx+2]
            except ValueError:
                pass
        return domain, owner, repo
    return None, None, None

def _newest_release(releases):
    # From a releases list, return the newest non-draft release (pre-releases
    # included). Sort by published_at ourselves so we don't rely on API ordering.
    published = [r for r in releases if not r.get("draft")]
    published.sort(key=lambda r: r.get("published_at") or "", reverse=True)
    return published[0] if published else None

def _fetch_json(url, headers):
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req) as response:
        return json.loads(response.read().decode('utf-8'))

def get_latest_release(domain, owner, repo, include_prerelease=False):
    try:
        if domain == "github.com":
            # Read GitHub upstreams via the public REST API directly (no `gh` CLI).
            headers = {'User-Agent': 'Mozilla/5.0'}
            if GH_UPSTREAM_TOKEN:
                headers['Authorization'] = f"Bearer {GH_UPSTREAM_TOKEN}"
            base = f"https://api.github.com/repos/{owner}/{repo}/releases"
        else:
            # Gitea/Forgejo-compatible REST API (e.g. git.etawen.dev).
            headers = {'User-Agent': 'Mozilla/5.0'}
            base = f"https://{domain}/api/v1/repos/{owner}/{repo}/releases"

        if include_prerelease:
            # /releases/latest skips pre-releases; fetch the list and pick newest.
            return _newest_release(_fetch_json(f"{base}?per_page=20&limit=20", headers))
        return _fetch_json(f"{base}/latest", headers)
    except Exception as e:
        print(f"Error fetching {domain}/{owner}/{repo}: {e}")
        return None

def _release_headers(extra=None):
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if TOKEN:
        headers["Authorization"] = f"token {TOKEN}"
    if extra:
        headers.update(extra)
    return headers

def _release_send(method, url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, method=method,
                                 headers=headers or _release_headers())
    with urllib.request.urlopen(req) as response:
        return response.status, response.read()

def release_get_json(path):
    url = f"{API_URL}/{path.lstrip('/')}"
    try:
        _, body = _release_send("GET", url, headers=_release_headers())
        return json.loads(body) if body else None
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise

def create_release(tag, name, body):
    # Emulate `gh release create ... || true`: reuse the release if it exists.
    existing = release_get_json(f"repos/{OWNER}/{REPO}/releases/tags/{tag}")
    if existing:
        return existing
    payload = json.dumps({"tag_name": tag, "name": name, "body": body}).encode()
    _, resp = _release_send(
        "POST", f"{API_URL}/repos/{OWNER}/{REPO}/releases",
        data=payload, headers=_release_headers({"Content-Type": "application/json"}))
    return json.loads(resp)

def _multipart_body(field, filename, filebytes):
    # urllib has no multipart builder, so assemble the form-data body by hand.
    boundary = "----ForgejoBoundary" + uuid.uuid4().hex
    crlf = b"\r\n"
    disposition = f'Content-Disposition: form-data; name="{field}"; filename="{filename}"'
    body = b"".join([
        b"--", boundary.encode(), crlf,
        disposition.encode(), crlf,
        b"Content-Type: application/octet-stream", crlf, crlf,
        filebytes, crlf,
        b"--", boundary.encode(), b"--", crlf,
    ])
    return f"multipart/form-data; boundary={boundary}", body

def upload_asset(release_id, filepath):
    filename = os.path.basename(filepath)
    with open(filepath, "rb") as f:
        filebytes = f.read()
    query = urllib.parse.urlencode({"name": filename})
    if IS_GITHUB:
        content_type, body = "application/octet-stream", filebytes
        base = "https://uploads.github.com"
    else:
        content_type, body = _multipart_body("attachment", filename, filebytes)
        base = API_URL
    url = f"{base}/repos/{OWNER}/{REPO}/releases/{release_id}/assets?{query}"
    _, resp = _release_send("POST", url, data=body,
                            headers=_release_headers({"Content-Type": content_type}))
    return json.loads(resp)

def delete_asset(release_id, asset_id):
    prefix = "" if IS_GITHUB else f"{release_id}/"
    url = f"{API_URL}/repos/{OWNER}/{REPO}/releases/{prefix}assets/{asset_id}"
    status, _ = _release_send("DELETE", url, headers=_release_headers())
    return status == 204

def publish_to_mirror():
    print("\nPublishing payloads to the mirror release...")
    if not TOKEN:
        print("  No FORGEJO_TOKEN/GITHUB_TOKEN set; skipping release publish.")
        return
    if not os.path.isdir(PAYLOADS_DIR):
        print("  No payloads directory; nothing to publish.")
        return
    files = sorted(
        os.path.join(PAYLOADS_DIR, name)
        for name in os.listdir(PAYLOADS_DIR)
        if os.path.isfile(os.path.join(PAYLOADS_DIR, name))
    )
    if not files:
        print("  No payloads to upload.")
        return

    release = create_release(
        MIRROR_TAG, "Payloads Mirror", "Automated mirror of payloads.")
    if not release:
        print("  Error: could not create or fetch the mirror release.")
        return
    release_id = release["id"]
    existing = {asset["name"]: asset["id"] for asset in release.get("assets", [])}

    for filepath in files:
        filename = os.path.basename(filepath)
        if filename in existing:
            print(f"  Replacing existing asset: {filename}...")
            delete_asset(release_id, existing[filename])
        else:
            print(f"  Uploading new asset: {filename}...")
        upload_asset(release_id, filepath)

def score_asset(name, asset_pattern=None, has_extract=False, preferred_ext=".elf"):
    """Rank a release asset as the payload to mirror; -1 or lower means unusable."""
    name_lower = name.lower()

    # asset_pattern filters first so it also applies to zip assets
    # (e.g. picking the standalone zip out of several variants).
    if asset_pattern and not re.search(asset_pattern, name, re.IGNORECASE):
        return -1

    # If we already have extract_file, we might be looking for a zip
    if has_extract and name.endswith(".zip"):
        return 20

    if not (name.endswith(".elf") or name.endswith(".bin")):
        if not name.endswith(preferred_ext):
            return -1

    score = 0
    if name.endswith(preferred_ext):
        score += 5
    if "ps5" in name_lower:
        score += 10
    if "ps4" in name_lower:
        score -= 10
    if "install" in name_lower:
        score -= 5
    score -= len(name) / 100.0
    return score


def select_asset(assets, repo_name, asset_pattern=None, has_extract=False):
    """Return the best-scoring usable asset, preferring PS5 builds, or None."""
    preferred_ext = ".bin" if "etaHEN" in repo_name else ".elf"
    selected_asset = None
    best_score = -2
    for asset in assets:
        score = score_asset(asset["name"], asset_pattern, has_extract, preferred_ext)
        if score > best_score:
            best_score = score
            selected_asset = asset
    return selected_asset if best_score > -1 else None


def download_file(url, filename):
    if not os.path.exists(PAYLOADS_DIR):
        os.makedirs(PAYLOADS_DIR)

    filepath = os.path.join(PAYLOADS_DIR, filename)
    print(f"  Downloading {filename}...")
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req) as response:
            with open(filepath, 'wb') as f:
                f.write(response.read())
        return True
    except Exception as e:
        print(f"  Error downloading {filename}: {e}")
        return False

def calculate_checksum(filepath):
    sha256 = hashlib.sha256()
    try:
        with open(filepath, 'rb') as f:
            while True:
                chunk = f.read(8192)
                if not chunk:
                    break
                sha256.update(chunk)
        return sha256.hexdigest()
    except Exception as e:
        print(f"  Error calculating checksum: {e}")
        return None

def reorder_item(item):
    order = ["name", "filename", "url", "source", "source_direct", "asset_pattern", "extract_file", "description", "last_update", "version", "category", "checksum", "icon_key", "static", "prerelease"]
    new_item = {}
    for key in order:
        if key in item:
            new_item[key] = item[key]
    for key in item:
        if key not in new_item:
            new_item[key] = item[key]
    return new_item

def update_readme():
    payloads = load_catalog()
    if not payloads:
        print(f"Error: {JSON_FILE} not found or empty. Cannot update README.")
        return

    table_rows = [
        "| Payload | Version | Description | Last Updated | Source | Download |",
        "| --- | --- | --- | --- | --- | --- |"
    ]
    
    for item in payloads:
        name = item.get("name", "Unknown")
        version = item.get("version", "Unknown")
        description = item.get("description", "")
        last_update = item.get("last_update", "Unknown")
        source = item.get("source")
        url = item.get("url", "#")
        
        if not description:
            description = "No description provided."
            
        source_cell = f"[Source]({source})" if item.get("source") else "Manual upload"
        table_rows.append(f"| **{name}** | `{version}` | {description} | `{last_update}` | {source_cell} | [Download]({url}) |")
        
    table_content = "\n".join(table_rows)
    readme_path = "README.md"
    
    template = f"""# PS5 Payloads Mirror

This repository contains an automated mirror of useful payloads for the PlayStation 5.

## Available Payloads

<!-- PAYLOADS_START -->
{table_content}
<!-- PAYLOADS_END -->

## Support & Suggestions

If you have suggestions for a new payload to be added or if there's an important issue with some payload, please report them in the [Issues section]({PUBLIC_SERVER_URL}/{OWNER}/{REPO}/issues/new).
"""

    if not os.path.exists(readme_path):
        print(f"Creating {readme_path}...")
        with open(readme_path, "w") as f:
            f.write(template)
    else:
        print(f"Updating {readme_path}...")
        with open(readme_path, "r") as f:
            content = f.read()
            
        start_marker = "<!-- PAYLOADS_START -->"
        end_marker = "<!-- PAYLOADS_END -->"
        
        if start_marker in content and end_marker in content:
            pattern = re.compile(f"{start_marker}.*?{end_marker}", re.DOTALL)
            new_content = pattern.sub(f"{start_marker}\\n{table_content}\\n{end_marker}", content)
            if IS_GITHUB:
                new_content = new_content.replace(
                    "https://git.richey.dev/miles/raring-payloads-mirror/issues/new",
                    f"{PUBLIC_SERVER_URL}/{OWNER}/{REPO}/issues/new")
            with open(readme_path, "w") as f:
                f.write(new_content)
        else:
            print("Markers not found in README.md. Appending table at the end.")
            with open(readme_path, "a") as f:
                f.write(f"\n## Available Payloads\n\n{start_marker}\n{table_content}\n{end_marker}\n")


def get_mirror_assets():
    release = release_get_json(f"repos/{OWNER}/{REPO}/releases/tags/{MIRROR_TAG}")
    return {asset["name"] for asset in (release or {}).get("assets", [])}

def cleanup_and_record_stats():
    print("\nChecking for stale release assets to record stats and clean up...")
    if not TOKEN:
        print("  No FORGEJO_TOKEN/GITHUB_TOKEN set; skipping stale asset cleanup.")
        return

    try:
        payloads = load_catalog()
        expected_files = {p["filename"] for p in payloads if "filename" in p}

        release_info = release_get_json(f"repos/{OWNER}/{REPO}/releases/tags/{MIRROR_TAG}")
        if not release_info:
            print("  Mirror release not found; nothing to clean up.")
            return
        release_id = release_info["id"]
        assets = release_info.get("assets", [])

        # Load existing stats
        stats = {}
        if os.path.exists(STATS_FILE):
            try:
                with open(STATS_FILE, "r") as f:
                    stats = json.load(f)
            except Exception:
                pass
                
        deleted_count = 0
        stats_updated = False
        
        for asset in assets:
            asset_name = asset["name"]
            asset_id = asset["id"]
            download_count = asset.get("download_count", 0)
            
            if asset_name not in expected_files:
                print(f"  Recording stats for stale asset: {asset_name} (Downloads: {download_count})...")
                stats[asset_name] = {
                    "download_count": download_count,
                    "deleted_at": datetime.now().strftime("%Y-%m-%d")
                }
                stats_updated = True
                
                print(f"  Removing stale asset: {asset_name} (ID: {asset_id})...")
                delete_asset(release_id, asset_id)
                print(f"  Successfully removed {asset_name}.")
                deleted_count += 1
                
        if stats_updated:
            with open(STATS_FILE, "w") as f:
                json.dump(stats, f, indent=2)
                
        if deleted_count == 0:
            print("  No stale assets to remove.")
        else:
            print(f"  Removed {deleted_count} stale assets and recorded their stats.")
                
    except Exception as e:
        raise RuntimeError("Error cleaning up release assets") from e


def publish_static_payload(item, mirror_assets):
    # Static payloads have no upstream release to track: the binary is
    # committed under static/ and updated by hand (see add_static_payload.py).
    filename = item.get("filename")
    static_path = os.path.join(STATIC_DIR, filename or "")
    print(f"Checking static payload {item.get('name')}...")
    if not filename or not os.path.isfile(static_path):
        print(f"  Error: {static_path} is missing; leaving entry unchanged.")
        return
    item["checksum"] = calculate_checksum(static_path)
    if filename in mirror_assets:
        print(f"  Already published ({item.get('version')})")
        return
    print(f"  Staging {filename} for upload...")
    shutil.copyfile(static_path, os.path.join(PAYLOADS_DIR, filename))

def update_payloads():
    os.makedirs(PAYLOADS_DIR, exist_ok=True)
    payloads = load_catalog()
    if not payloads:
        print(f"Error: {JSON_FILE} not found or empty.")
        return

    mirror_assets = get_mirror_assets()

    updated = False
    for item in payloads:
        if item.get("static"):
            publish_static_payload(item, mirror_assets)
            continue

        source = item.get("source")
        if not source:
            continue

        domain, owner, repo_name = get_repo_info(source)
        if not owner:
            continue
            
        # /releases/latest skips pre-releases; entries with "prerelease": true
        # fetch the release list and take the newest one instead.
        include_prerelease = bool(item.get("prerelease"))
        print(f"Checking {owner}/{repo_name} on {domain}...")
        release = get_latest_release(domain, owner, repo_name, include_prerelease)
        if not release:
            continue
            
        assets = release.get("assets", [])
        if not assets:
            continue
            
        selected_asset = select_asset(
            assets, repo_name,
            asset_pattern=item.get("asset_pattern"),
            has_extract="extract_file" in item,
        )

        if selected_asset:
            gh_url = selected_asset["browser_download_url"]
            original_filename = selected_asset["name"]
            new_version = release["tag_name"]
            new_date = release["published_at"][:10]
            is_zip = original_filename.endswith(".zip")
            
            proposed_name = repo_name
            final_name = item.get("name", proposed_name)
            
            # Format: final_name_version.ext
            if is_zip:
                ext = "elf"
            else:
                ext = original_filename.rsplit('.', 1)[1] if '.' in original_filename else "bin"
            
            new_filename = f"{final_name}_{new_version}.{ext}"
            
            filepath = os.path.join(PAYLOADS_DIR, new_filename)
            needs_download = (
                item.get("version") != new_version or 
                item.get("filename") != new_filename or
                new_filename not in mirror_assets
            )
            
            if needs_download:
                print(f"  Update found: {item.get('version', 'none')} -> {new_version}")
                
                # Delete old file
                if item.get("filename") and item["filename"] != new_filename:
                    old_path = os.path.join(PAYLOADS_DIR, item["filename"])
                    if os.path.exists(old_path):
                        print(f"  Removing old file {item['filename']}...")
                        os.remove(old_path)

                success = False
                extract_file = item.get("extract_file")
                
                if is_zip:
                    print(f"  Processing ZIP update: {original_filename}")
                    with tempfile.NamedTemporaryFile(delete=False) as tmp_file:
                        tmp_path = tmp_file.name
                    
                    try:
                        req = urllib.request.Request(gh_url, headers={'User-Agent': 'Mozilla/5.0'})
                        with urllib.request.urlopen(req) as response:
                            with open(tmp_path, 'wb') as f:
                                f.write(response.read())
                        
                        with zipfile.ZipFile(tmp_path, 'r') as z:
                            if not extract_file:
                                elf_files = [f for f in z.namelist() if f.lower().endswith('.elf')]
                                if len(elf_files) == 1:
                                    extract_file = elf_files[0]
                                    print(f"  Auto-detected internal file: {extract_file}")
                                elif len(elf_files) > 1:
                                    print(f"  Error: Multiple .elf files in zip and no extract_file in JSON.")
                                    os.remove(tmp_path)
                                    continue
                                else:
                                    print(f"  Error: No .elf files found in zip.")
                                    os.remove(tmp_path)
                                    continue
                            
                            print(f"  Extracting {extract_file} to {new_filename}...")
                            with z.open(extract_file) as source_f, open(filepath, 'wb') as target_f:
                                shutil.copyfileobj(source_f, target_f)
                        os.remove(tmp_path)
                        success = True
                    except Exception as e:
                        print(f"  Error processing zip update: {e}")
                        if os.path.exists(tmp_path):
                            os.remove(tmp_path)
                else:
                    success = download_file(gh_url, new_filename)
                    # If we switched from zip to direct file, remove extract_file
                    if success and "extract_file" in item:
                        del item["extract_file"]

                if success:
                    item["name"] = final_name
                    item["version"] = new_version
                    item["filename"] = new_filename
                    item["url"] = f"{BASE_URL}/{new_filename}"
                    item["source_direct"] = gh_url
                    item["last_update"] = new_date
                    item["checksum"] = calculate_checksum(filepath)
                    if extract_file and is_zip:
                        item["extract_file"] = extract_file
                    updated = True
                else:
                    print(f"  Skipping update due to download failure.")
            else:
                print(f"  Already up to date ({new_version})")
        else:
            print(f"  No suitable asset found for {source}")
                
    for item in payloads:
        if item.get("filename"):
            item["url"] = f"{BASE_URL}/{item['filename']}"
            
    payloads.sort(key=lambda x: x.get("last_update", ""), reverse=True)
    payloads = [reorder_item(p) for p in payloads]
    
    save_catalog(payloads)
    prune_icons(payloads)
    
    if updated:
        print(f"\nSuccessfully updated files and sorted {JSON_FILE}")
    else:
        print(f"\nSorted {JSON_FILE} (no new files downloaded).")
        
    update_readme()
    publish_to_mirror()
    cleanup_and_record_stats()

if __name__ == "__main__":
    update_payloads()
