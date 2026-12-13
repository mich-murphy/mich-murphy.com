#!/usr/bin/env bash
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

tmp=$(mktemp -d) || exit 1
trap 'rm -rf "$tmp"' EXIT

checks=0 failed=()

check() {
  local name=$1
  shift
  checks=$((checks + 1))
  printf '\n==> %s\n' "$name"
  if "$@"; then
    echo "ok"
  else
    failed+=("$name")
  fi
}

check_site() {
  local site=$tmp/public
  scripts/build.sh --destination "$site" &&
    scripts/postbuild.py "$site" &&
    lychee --offline --no-progress --include-fragments --index-files index.html --root-dir "$site" \
      --exclude '#_$' "$site/**/*.html"
}

check_oxipng() {
  local want have
  want=$(sed -nE 's/^ *OXIPNG_VERSION: *([0-9.]+) *$/\1/p' .github/workflows/hugo.yaml)
  have=$(oxipng --version | awk '{ print $2 }')
  if [ -z "$want" ] || [ "$want" != "$have" ]; then
    echo "the workflow's OXIPNG_VERSION is '$want', but the flake's oxipng is '$have'; update the workflow (README)" >&2
    return 1
  fi
}

check_timezone() {
  local want have
  want=$(sed -nE 's/^timeZone *= *"([^"]+)" *$/\1/p' hugo.toml)
  have=$(sed -nE 's/^ *TZ: *([^ ]+) *$/\1/p' .github/workflows/hugo.yaml)
  if [ -z "$want" ] || [ "$want" != "$have" ]; then
    echo "hugo.toml's timeZone is '$want', but .github/workflows/hugo.yaml's TZ is '$have'; update both to match" >&2
    return 1
  fi
}

check_vale() {
  if ! vale --no-wrap README.md AGENTS.md; then
    echo "vale: fix the flagged text to match the Google developer documentation style" >&2
    return 1
  fi
}

shell=(scripts/*.sh tests/*/run.sh)
check "shellcheck: shell scripts" shellcheck "${shell[@]}"
check "shfmt: shell formatting" shfmt -d "${shell[@]}"
check "ruff check: Python lint" ruff check scripts tests
check "ruff format: Python formatting" ruff format --check scripts tests
check "biome: CSS and JavaScript" biome ci --error-on-warnings
check "actionlint: workflows" actionlint
check "oxipng: the workflow pins the flake's version" check_oxipng
check "timezone: hugo.toml matches workflow TZ" check_timezone
check "zizmor: workflow security" zizmor --offline --no-progress --persona pedantic .github
check "refs: files named in comments exist" python3 scripts/check-refs.py
check "comments: suppressions, markers and commented-out code" python3 scripts/check-comments.py
check "vale: Google developer documentation style" check_vale
check "tests: Python" python3 -m unittest discover --quiet -s tests/python
check "tests: search.js" node --test tests/js/*.test.mjs
check "tests: templates" tests/templates/run.sh
check "tests: search index" tests/search-index/run.sh
check "site: build, postbuild.py and lychee's link check" check_site

echo
if [ ${#failed[@]} -gt 0 ]; then
  echo "check: ${#failed[@]} of $checks failed:" >&2
  printf '  %s\n' "${failed[@]}" >&2
  exit 1
fi
echo "check: all $checks passed"
