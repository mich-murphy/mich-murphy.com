# Site assets

This page describes the site's fonts, favicons, and social cards. It explains
how to regenerate the source assets when you change them.

## Fonts

The site uses four faces from GitHub Next's
[Monaspace](https://monaspace.githubnext.com/) 1.400. The fonts use the SIL Open
Font License 1.1. The license's reserved font names can't be reused for the
modified fonts, so the subsets use the element symbols in their family names.
The following table lists their roles:

| Face | Subset family | Role |
| --- | --- | --- |
| Argon | `MM Ar` | Prose, UI, and code. |
| Xenon | `MM Xe` | Headings. |
| Radon | `MM Rn` | Code comments. |
| Krypton | `MM Kr` | Build-generated details such as dates, commits, file paths, Contents progress, and footer figures. |

[`assets/css/main.css`](../assets/css/main.css) declares the web fonts and
metric-adjusted local monospace fallbacks to reduce layout shifts when the web
fonts arrive.

[`scripts/fonts.py`](../scripts/fonts.py) downloads the pinned Monaspace
release. It generates the per-face WOFF2 subsets in
[`static/fonts/`](../static/fonts/) and the TTFs for social cards in
[`assets/fonts/`](../assets/fonts/). Both directories hold a copy of the license:
[web font license](../static/fonts/LICENSE-Monaspace.txt) and
[social card font license](../assets/fonts/LICENSE-Monaspace.txt).

## Regenerate fonts

From the repository root, run the font generator:

```sh
nix develop -c scripts/fonts.py
```

Review and commit the generated files.

## Regenerate favicons

[`scripts/favicons.py`](../scripts/favicons.py) draws the icons from the mark
in [`layouts/_partials/mark.html`](../layouts/_partials/mark.html) and the
palette in `main.css`. Hugo serves the icons and web fonts as-is from
[`static/`](../static/). To regenerate the SVG favicon, PNG favicon, and Apple
Touch Icon, run:

```sh
nix develop -c scripts/favicons.py
```

## Social cards

Each post has a 1,200 × 630 pixel link preview at `/POST_SLUG/card.png`, where
`POST_SLUG` is the last part of the post's URL. The
[social card partial](../layouts/_partials/social-card.html) draws the title,
publication date, and estimated reading time onto one of the three PNG bases
in [`assets/images/`](../assets/images/). The files `card-base-1.png`,
`card-base-2.png`, and `card-base-3.png` contain the header and an empty framed
box. Each adds one increment of box height. The build selects the base that
fits the wrapped title at the chosen font size.

If a title can't fit in three lines even at the smallest size or uses a
character outside the configured font ranges, the build fails. The
[post-build script](maintenance.md#build-the-site) compresses the generated
cards losslessly.

## Regenerate social card bases

The base generator and the Hugo template share the box geometry in
[`data/card.toml`](../data/card.toml) and take their colors from the dark
palette in `main.css`. To update the bases, follow these steps:

1. Edit [`scripts/card-base.html`](../scripts/card-base.html) or
   `data/card.toml`.
2. With Google Chrome or Chromium available, run the base generator. If the
   script doesn't find the browser, set `CHROME` to its executable path
   before running the command:

   ```sh
   scripts/card-base.sh
   ```

3. Review and commit the new PNGs.

## Add characters to social card fonts

If a title needs a character that Monaspace supports but the card subset
excludes, add it to the supported ranges in
[`data/card_chars.toml`](../data/card_chars.toml), then
[regenerate the fonts](#regenerate-fonts). The font generator and the card
partial both read these ranges.
