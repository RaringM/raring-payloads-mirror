#!/usr/bin/env bash
set -euo pipefail
: "${GITHUB_TOKEN:?Missing release token}"
python3 -m unittest discover -s tests
python3 update_payloads.py
python3 -m ci.check_catalog

git add payloads.json payloads_v2.json icons.json README.md download_stats.json
if git diff --cached --quiet; then exit 0; fi
if [[ "$GITHUB_SERVER_URL" == https://github.com ]]; then
    git config user.name 'github-actions[bot]'
    git config user.email '41898282+github-actions[bot]@users.noreply.github.com'
else
    git config user.name 'forgejo-actions[bot]'
    git config user.email 'forgejo-actions[bot]@noreply.git.richey.dev'
fi
git commit -m "Auto-update payloads.json metadata"
git push origin HEAD:refs/heads/main
