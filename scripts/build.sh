#!/usr/bin/env bash
set -euo pipefail

want=$("$(dirname "$0")/hugo-version.sh")
if ! command -v hugo >/dev/null; then
  echo "build: hugo isn't on PATH; run this in the devShell: nix develop -c scripts/build.sh" >&2
  exit 1
fi
have=$(hugo version)
have=${have#hugo v}
have=${have%% *}
have=${have%%[-+]*}
if [ "$have" != "$want" ]; then
  echo "build: hugo.toml pins Hugo $want, but $(command -v hugo) is $have." >&2
  echo "build: install Hugo $want, or update the pin as described in docs/maintenance.md" >&2
  exit 1
fi

exec hugo build --gc --minify --panicOnWarning --cleanDestinationDir "$@"
