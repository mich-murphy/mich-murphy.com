#!/usr/bin/env bash
set -euo pipefail

config=$(dirname "$0")/../hugo.toml

version=$(awk '
  /^[[:space:]]*\[/ { in_table = /^[[:space:]]*\[module\.hugoVersion\][[:space:]]*(#.*)?$/; next }
  in_table && /^[[:space:]]*min[[:space:]]*=/ {
    if (match($0, /"[^"]*"/)) print substr($0, RSTART + 1, RLENGTH - 2)
    exit
  }
' "$config")

if [[ ! $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  echo "hugo-version: no version like \"0.166.0\" for min under [module.hugoVersion] in $config" >&2
  exit 1
fi
echo "$version"
