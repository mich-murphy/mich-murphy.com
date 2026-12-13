#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

chrome=${CHROME:-}
if [ -z "$chrome" ]; then
  for candidate in google-chrome google-chrome-stable chromium chromium-browser \
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"; do
    if command -v "$candidate" >/dev/null; then
      chrome=$candidate
      break
    fi
  done
fi
if [ -z "$chrome" ]; then
  echo "card-base: found no Google Chrome or Chromium; set CHROME to the browser's path" >&2
  exit 1
fi
tmp=$(mktemp -d)
pid=
trap 'if [ -n "$pid" ]; then kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true; fi; rm -rf "$tmp"' EXIT

sed -n '/^<svg/,/^<\/svg>/p' layouts/_partials/mark.html >"$tmp/mark.svg"
# Chrome blocks cross-file @font-face loads on file:// opaque origins: https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS/Errors/CORSRequestNotHttp
font=$(base64 <static/fonts/MMAr-Regular.woff2 | tr -d '\n')

dark() {
  local value
  value=$(sed -nE "s/^ *--$1: light-dark\((#[0-9a-f]{6}), (#[0-9a-f]{6})\);.*/\2/p" assets/css/main.css)
  if [ -z "$value" ]; then
    echo "card-base: assets/css/main.css has no --$1: light-dark(#rrggbb, #rrggbb);" >&2
    exit 1
  fi
  echo "$value"
}
bg=$(dark bg)
fg=$(dark fg)
muted=$(dark muted)

geometry=$(sed -nE 's/^([a-z0-9_]+) *= *([0-9]+) *$/\1=\2/p' data/card.toml | tr '\n' ' ')
for key in box_left box_width base pitch centre2; do
  case " $geometry" in
    *" $key="*) ;;
    *)
      echo "card-base: data/card.toml has no $key" >&2
      exit 1
      ;;
  esac
done

for lines in 1 2 3; do
  out=assets/images/card-base-$lines.png
  awk -v font="data:font/woff2;base64,$font" -v mark="$tmp/mark.svg" -v lines="$lines" \
    -v bg="$bg" -v fg="$fg" -v muted="$muted" -v geometry="$geometry" '
    BEGIN { n = split(geometry, pairs, " ") }
    $0 == "@MARK@" { while ((getline l <mark) > 0) print l; next }
    {
      sub(/url\(@FONT@\)/, "url(" font ")"); sub(/@LINES@/, lines)
      sub(/@BG@/, bg); sub(/@FG@/, fg); sub(/@MUTED@/, muted)
      for (i = 1; i <= n; i++) { split(pairs[i], kv, "="); gsub("@" kv[1] "@", kv[2]) }
      print
    }
  ' scripts/card-base.html >"$tmp/card-base.html"

  "$chrome" --headless --disable-gpu --hide-scrollbars --no-first-run --no-default-browser-check \
    --use-mock-keychain --user-data-dir="$tmp/profile-$lines" --force-device-scale-factor=1 \
    --window-size=1200,630 --screenshot="$tmp/card.png" "file://$tmp/card-base.html" 2>"$tmp/chrome.log" &
  pid=$!
  for _ in $(seq 300); do
    if grep -q 'written to file' "$tmp/chrome.log" || ! kill -0 "$pid" 2>/dev/null; then break; fi
    sleep 0.1
  done
  kill "$pid" 2>/dev/null || true
  wait "$pid" 2>/dev/null || true
  pid=
  if ! grep -q 'written to file' "$tmp/chrome.log"; then
    echo "card-base: Chrome wrote no screenshot for $out:" >&2
    cat "$tmp/chrome.log" >&2
    exit 1
  fi

  size=$(file "$tmp/card.png")
  case $size in
    *'1200 x 630'*) ;;
    *)
      echo "card-base: expected a 1200x630 PNG for $out, got: $size" >&2
      exit 1
      ;;
  esac
  mv "$tmp/card.png" "$out"
  echo "card-base: wrote $out"
done
