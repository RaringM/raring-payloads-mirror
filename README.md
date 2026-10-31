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
| **slopkit** | `v0.1.2` | Installs the SlopKit media tile and seeds its managed offline cache. | `2026-10-10` | [Source](https://git.richey.dev/miles/slopkit/releases) | [Download](https://git.richey.dev/miles/raring-payloads-mirror/releases/download/payloads-mirror/slopkit_v0.1.2.elf) |
| **ps5-gtav-menu** | `v0.2.0` | GTA V mod menu daemon for PS5 (standalone build) | `2026-10-10` | [Source](https://github.com/RaringM/ps5-gtav-menu/releases) | [Download](https://git.richey.dev/miles/raring-payloads-mirror/releases/download/payloads-mirror/ps5-gtav-menu_v0.2.0.elf) |
| **np-fake-signin** | `v1.4` | Fake PlayStation Network sign-in payload for offline play | `2026-10-02` | [Source](https://git.etawen.dev/earthonion/np-fake-signin/releases) | [Download](https://git.richey.dev/miles/raring-payloads-mirror/releases/download/payloads-mirror/np-fake-signin_v1.4.elf) |
| **kstuff-lite-dr** | `1.2-dr-test1` | drakmor's fork of kstuff-lite | `2026-05-31` | [Source](https://github.com/drakmor/kstuff-lite/releases) | [Download](https://git.richey.dev/miles/raring-payloads-mirror/releases/download/payloads-mirror/kstuff-lite-dr_1.2-dr-test1.elf) |
| **kstuff-toggle** | `0.6` | Boost homebrew game performance on your PS5 by disabling Kstuff after launching the game. | `2026-05-07` | [Source](https://github.com/EchoStretch/kstuff-toggle/releases) | [Download](https://git.richey.dev/miles/raring-payloads-mirror/releases/download/payloads-mirror/kstuff-toggle_0.6.elf) |
| **kstuff** | `v1.6.7` | Dynamically patches the PS5 kernel to bypass security | `2026-01-04` | [Source](https://github.com/EchoStretch/kstuff/releases) | [Download](https://git.richey.dev/miles/raring-payloads-mirror/releases/download/payloads-mirror/kstuff_v1.6.7.elf) |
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
