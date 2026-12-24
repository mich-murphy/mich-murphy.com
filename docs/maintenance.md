# Build and maintain the site

This page explains how to build and check the site, update its pinned tools,
and build a source export without Git history. It also describes what CI runs
before publishing the site.

## Open a Nix shell

Use [Nix with flakes enabled](https://nixos.org/download/). The flake pins
nixpkgs to a commit, so its tool versions stay fixed until you update the pin.
The following table lists the two shells:

| Command | Tools |
| --- | --- |
| `nix develop` | Hugo, oxipng, Python with fontTools and Brotli, linters, lychee, and Node. |
| `nix develop .#ci` | Hugo, oxipng, linters, lychee, and Node. This shell doesn't add the font tooling; the CI runner provides Python. |

If you use direnv, the repository's `.envrc` loads the default flake shell.
To preview changes with live reload in that shell, run:

```sh
hugo server
```

## Update Hugo

[`hugo.toml`](../hugo.toml) holds the version in `min` under
`[module.hugoVersion]`. [`scripts/hugo-version.sh`](../scripts/hugo-version.sh)
reads it. The build wrapper checks the numeric version, ignoring build and
edition suffixes, and CI installs the corresponding release. If the flake
still supplies the old version, the build wrapper fails. If the workflow
still pins the old checksum, its **Install Hugo** step fails.

To update all three pins, follow these steps:

1. Set `min` in `hugo.toml` to the new Hugo version.
2. In [`flake.nix`](../flake.nix), pin `nixpkgs` to a nixos-unstable commit
   that provides that Hugo version. Refresh the lock file and verify the
   resulting version:

   ```sh
   nix flake lock
   nix develop -c hugo version
   ```

3. Set `HUGO_SHA256` in the [workflow](../.github/workflows/hugo.yaml) to the
   SHA-256 for the standard Linux AMD64 release, not the `extended` or
   `withdeploy` tarball. Replace `HUGO_VERSION` with the new version number
   without the leading `v`, then run:

   ```sh
   curl -fsSL https://github.com/gohugoio/hugo/releases/download/vHUGO_VERSION/hugo_HUGO_VERSION_checksums.txt |
     grep ' hugo_HUGO_VERSION_linux-amd64.tar.gz$'
   ```

4. If the flake update also changes oxipng, [update the workflow's oxipng pins](#update-oxipng).
5. Run the [local checks](#run-local-checks) to build with the new Hugo version.

## Update oxipng

CI installs oxipng from its release, just as it does Hugo. The local check
fails if the workflow's `OXIPNG_VERSION` differs from the flake's version.
If a nixpkgs update changes oxipng, follow these steps:

1. Find the flake's oxipng version:

   ```sh
   nix develop -c oxipng --version
   ```

2. Set `OXIPNG_VERSION` in the [workflow](../.github/workflows/hugo.yaml) to
   that version. Set `OXIPNG_SHA256` to the SHA-256 for the Linux x86-64 musl
   tarball. The release page lists the checksum beside the file. To compute
   it, replace `OXIPNG_RELEASE` with the version number without the leading
   `v`, then run:

   ```sh
   curl -fsSL https://github.com/oxipng/oxipng/releases/download/vOXIPNG_RELEASE/oxipng-OXIPNG_RELEASE-x86_64-unknown-linux-musl.tar.gz |
     sha256sum
   ```

## Build the site

In the default development shell, run the same build and post-build scripts
as CI:

```sh
scripts/build.sh && scripts/postbuild.py
```

[`scripts/build.sh`](../scripts/build.sh) checks the Hugo version and runs
`hugo build --gc --minify --panicOnWarning --cleanDestinationDir`.
`--panicOnWarning` makes any Hugo warning fail the build.

[`scripts/postbuild.py`](../scripts/postbuild.py) uses the Python standard
library and oxipng. It works on `public` unless you pass another directory.
The script does the following:

- Writes two figures into each generated site footer: the gzipped home page
  plus its preloaded assets and SVG icon, and the gzipped inline script. The
  home page preloads two fonts. The script uses the same calculation on macOS
  and Linux, with a fixed gzip timestamp. The figures describe initial page
  weight, not later search-index requests.
- Fails if an HTML file exceeds the [13 KiB gzip budget](design.md#page-weight-and-progressive-enhancement)
  or a page other than the home page contains a `<script>` tag. JSON-LD doesn't
  count because the browser treats it as data, not executable JavaScript.
- Uses oxipng to compress all PNGs losslessly, including social cards and PNG
  icons. It reports the aggregate size before and after compression.

`hugo server` doesn't run the post-build step. Its footer reads `build serve`
and omits both size figures.

## Run local checks

Before you push, run the full check suite from the repository root:

```sh
nix develop -c scripts/check.sh
```

[`scripts/check.sh`](../scripts/check.sh) attempts each check group even if an
earlier group fails. It lists failed groups at the end. The following table
shows what it runs:

| Check | What it checks |
| --- | --- |
| ShellCheck and shfmt | Shell script lint and formatting. |
| Ruff | Python lint and formatting, using [`ruff.toml`](../ruff.toml). |
| Biome | CSS and JavaScript, using [`biome.jsonc`](../biome.jsonc). |
| actionlint and zizmor | GitHub Actions workflow lint and offline security checks for the workflow and Dependabot settings. |
| Version and time zone | The workflow's oxipng pin matches the flake's version, and the workflow's `TZ` matches `timeZone` in `hugo.toml`. |
| [`scripts/check-refs.py`](../scripts/check-refs.py) | File references in scanned tracked files, including the README and these pages. |
| [`scripts/check-comments.py`](../scripts/check-comments.py) | Linter suppressions, unresolved markers, and commented-out code in supported source files. |
| [`tests/js/`](../tests/js/) | Search logic in `search-core.js` with the Node test runner. |
| [`tests/python/`](../tests/python/) | Post-build processing, favicon generation, and comment checking. |
| [`tests/templates/`](../tests/templates/) | Template helpers such as social card title wrapping. |
| [`tests/search-index/`](../tests/search-index/) | The search index for a fixture post. |
| Built site | Builds into a temporary directory and runs the post-build script, then uses lychee offline to check links and fragments in generated HTML. It excludes `#_`, the fragment the Contents sheet uses to close. |

The last check in `scripts/check.sh` builds the site and tests it in three
steps:

<picture>
  <source media="(max-width: 1150px)" srcset="images/site-checks-narrow.svg">
  <img src="images/site-checks.svg" alt="The check fails if Hugo reports an error or a warning, if a page is too large or has JavaScript that it should not have, or if an internal link is broken. Otherwise, the built site passes.">
</picture>

**Figure 1.** Each step runs only if the one before it passes.

[`.editorconfig`](../.editorconfig) sets whitespace conventions. If a
formatting check fails, use the matching formatter to fix it. The following
commands write changes rather than report them:

```sh
shfmt -w scripts/*.sh tests/*/run.sh
ruff format scripts tests
biome check --write
```

## CI jobs

The workflow runs for pushes to `main`, pull requests, and manual dispatches.
It has three jobs:

| Job | What it does |
| --- | --- |
| Build | Checks out full Git history, installs Hugo and oxipng from their releases, and verifies their tarball checksums. It runs the build and post-build scripts and uploads `public` as a Pages artifact. |
| Lint | Runs `scripts/check.sh` in the `ci` shell alongside Build. |
| Deploy | Publishes the artifact to GitHub Pages on pushes to `main` or manual runs on `main`, after Build and Lint pass. |

The workflow pins actions to commit hashes. The
[Dependabot settings](../.github/dependabot.yml) schedule monthly GitHub
Actions updates, group eligible action updates in one pull request, and
configure a seven-day cooldown.

## Build without Git

With `enableGitInfo` on, the build reads Git history. Outside a Git checkout,
such as in a tarball or `git archive` export, Git reports
`fatal: not a git repository`. If you build from an export, disable Git info.
From a shell with the pinned build tools, run:

```sh
HUGO_ENABLEGITINFO=false scripts/build.sh && scripts/postbuild.py
```

The colophon then takes its update date and commit details from
[`data/origin.toml`](../data/origin.toml). If a post has no entry, the colophon
shows its creation date but no update or commit details. It still shows the
source path and counts.
