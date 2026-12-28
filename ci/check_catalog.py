import json
from pathlib import Path
from urllib.request import urlopen

catalog = json.loads(Path('payloads_v2.json').read_text())
items = catalog['payloads']
if not items or items != json.loads(Path('payloads.json').read_text()):
    raise SystemExit('Empty or mismatched catalogs')
icons = json.loads(Path(catalog['icons_url']).read_text())['icons']
with urlopen('https://git.richey.dev/api/v1/repos/miles/raring-payloads-mirror/releases/tags/payloads-mirror', timeout=30) as response:
    assets = {(asset["name"], asset["browser_download_url"]) for asset in json.load(response)['assets'] if asset['size'] > 0}
for item in items:
    if (item["filename"], item["url"]) not in assets:
        raise SystemExit(f"Missing release asset for {item['name']}")
    if 'icon_key' in item and item['icon_key'] not in icons:
        raise SystemExit(f"Missing icon for {item['name']}")
print(f'Checked {len(items)} catalog entries against the public release')
