#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

cd "$here/../.."
HUGO_ENABLEGITINFO=false hugo build --logLevel warn --panicOnWarning \
  --contentDir "$here/content" --destination "$tmp/public" >/dev/null
python3 -m json.tool "$tmp/public/search.json" >"$tmp/search.json"
if [ "${1:-}" = --update ]; then
  cp "$tmp/search.json" "$here/expected.json"
fi
diff -u "$here/expected.json" "$tmp/search.json"
echo "search-index: search.json matches expected.json"
