#!/usr/bin/env bash
set -euo pipefail
dir=$(cd "$(dirname "$0")" && pwd)
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
hugo build --logLevel warn --source "$dir" --destination "$out" >/dev/null
cat "$out/index.html"
echo
