# PS5 Payloads Mirror

This repository contains an automated mirror of useful payloads for the PlayStation 5.

It is meant to be used **alongside** the official [ps5-payloads-mirror](https://github.com/itsPLK/ps5-payloads-mirror), so it only carries payloads that aren't already available there.

## Using with PS5 Payload Manager

In [PS5 Payload Manager](https://github.com/itsPLK/ps5-payload-manager), go to **Settings → Manage Sources → Add Source** and enter:

```
https://git.richey.dev/miles/raring-payloads-mirror/raw/branch/main/payloads_v2.json
```

## Available Payloads

<!-- PAYLOADS_START -->
| Payload | Version | Description | Last Updated | Source | Download |
| --- | --- | --- | --- | --- | --- |
| **kstuff-ng** | `v1.00` | No description provided. | `2026-11-30` | [Source](https://github.com/EchoStretch/kstuff-ng/releases) | [Download](https://git.richey.dev/miles/raring-payloads-mirror/releases/download/payloads-mirror/kstuff-ng_v1.00.elf) |
| **ps5-gtav-menu** | `v0.3.0` | GTA V mod menu daemon for PS5 (standalone build) | `2026-11-06` | [Source](https://github.com/RaringM/ps5-gtav-menu/releases) | [Download](https://git.richey.dev/miles/raring-payloads-mirror/releases/download/payloads-mirror/ps5-gtav-menu_v0.3.0.elf) |
| **raring-dpi** | `v0.4.0-rc3` | Standalone package installer with DPI/DPIv2 APIs and a WebUI on port 12800 (no etaHEN needed) | `2026-11-01` | [Source](https://git.richey.dev/miles/raring-dpi/releases) | [Download](https://git.richey.dev/miles/raring-payloads-mirror/releases/download/payloads-mirror/raring-dpi_v0.4.0-rc3.elf) |
| **kstuff-lite-dr-fpkg** | `v1.13-test8-fast` | drakmor's kstuff-lite build with fake PKG support (v1.13 test8, fast) | `2026-10-31` | Manual upload | [Download](https://git.richey.dev/miles/raring-payloads-mirror/releases/download/payloads-mirror/kstuff-lite-dr-fpkg_v1.13-test8-fast.elf) |
| **nexHEN** | `v1.00-RC5` | Homebrew enabler (HEN) payload for PS5 | `2026-10-31` | Manual upload | [Download](https://git.richey.dev/miles/raring-payloads-mirror/releases/download/payloads-mirror/nexHEN_v1.00-RC5.elf) |
| **slopkit** | `v0.1.2` | Installs the SlopKit media tile and seeds its managed offline cache. | `2026-10-10` | [Source](https://git.richey.dev/miles/slopkit/releases) | [Download](https://git.richey.dev/miles/raring-payloads-mirror/releases/download/payloads-mirror/slopkit_v0.1.2.elf) |
| **np-fake-signin** | `v1.4` | Fake PlayStation Network sign-in payload for offline play | `2026-10-02` | [Source](https://git.etawen.dev/earthonion/np-fake-signin/releases) | [Download](https://git.richey.dev/miles/raring-payloads-mirror/releases/download/payloads-mirror/np-fake-signin_v1.4.elf) |
<!-- PAYLOADS_END -->

## Support & Suggestions

If you have suggestions for a new payload to be added or if there's an important issue with some payload, please report them in the [Issues section](https://git.richey.dev/miles/raring-payloads-mirror/issues/new).

## Catalog schema & icons

`payloads.json` provides the legacy bare array format for compatibility with older tooling.
`payloads_v2.json` provides the newer catalog schema containing repository metadata (`name` and `icons_url: "icons.json"`).
Payloads reference an `icon_key`; `icons.json` maps those keys to base64 PNG,
JPEG or SVG data URIs under its `icons` object. Keys are content hashes, so
identical images share one entry. Images stay below 12,288 characters and remain
compatible with PS5 WebKit. `set_icon.py` and `add_payload.py` publish the image
data before saving the catalog reference. Updating payload releases preserves
these references. Payload Manager caches icon catalogs separately for seven days.

Icon tooling (`set_icon.py`, `add_payload.py`) needs Pillow: `pip install pillow`.

## Static payloads

Some payloads have no public release to track. Their binaries live in `static/` and are marked `"static": true` in the catalog. To add or update one:

```
python3 add_static_payload.py path/to/file.elf --name <name> --version <version> \
    [--description "..."] [--category "..."] [--author ...] [--icon @github-user]
```

This copies the file to `static/<name>_<version>.elf`, removes the previous version's file and updates the catalog. Commit the result; the next workflow run uploads the new file and removes the old one from the release.
