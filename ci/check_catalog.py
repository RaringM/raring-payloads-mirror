import json
from pathlib import Path
from update_payloads import BASE_URL, OWNER, REPO, MIRROR_TAG, release_get_json

catalog = json.loads(Path('payloads_v2.json').read_text())
items = catalog['payloads']
if not items or items != json.loads(Path('payloads.json').read_text()):
    raise SystemExit('Empty or mismatched catalogs')
icons = json.loads(Path(catalog['icons_url']).read_text())['icons']
release = release_get_json(f"repos/{OWNER}/{REPO}/releases/tags/{MIRROR_TAG}")
if not release:
    raise SystemExit('Missing mirror release')
assets = {asset['name']: asset['browser_download_url']
          for asset in release['assets'] if asset['size'] > 0}
for item in items:
    name = item['filename']
    if item['url'] != f"{BASE_URL}/{name}" or assets.get(name) != item['url']:
        raise SystemExit(f"Missing release asset for {item['name']}")
    if 'icon_key' in item and item['icon_key'] not in icons:
        raise SystemExit(f"Missing icon for {item['name']}")
print(f'Checked {len(items)} catalog entries against the public release')
