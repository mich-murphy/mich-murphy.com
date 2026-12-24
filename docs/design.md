# Site design

This page describes the site's page-weight budget, navigation, visual rules,
and how the templates and CSS fit together.

The site documents personal projects as a reference for the author and for
readers working on similar projects.

## Page weight and progressive enhancement

A regular page puts its HTML and one inline `<style>` in the first response.
Text can render in a fallback font without waiting for another request. The
[post-build script](../scripts/postbuild.py) caps each HTML file at 13 KiB
(13,312 bytes) after gzip compression. The budget aims to fit the first round
trip of a new connection after TLS, HTTP/2, and headers take their share.

Home page search is the only executable script. The site footer reports the
compressed script size and the total initial weight of the home page, not the
weight of the page you're reading. The rest of the interface uses HTML and CSS.
Without the script, the home page's tag and year menus link to hidden targets.
CSS applies one filter at a time with `:has(:target)`.

To focus search, press Ctrl+K, or Command+K on Apple platforms. The shortcut
uses a modifier rather than a single character such as `/`, which a stray
keystroke or speech input could trigger. See
[WCAG 2.1.4: Character Key Shortcuts](https://www.w3.org/WAI/WCAG22/Understanding/character-key-shortcuts.html).

## Contents

If a post has at least two entries in its table of contents, the site provides
these layouts regardless of pointer type:

- At viewport widths of 1,280 pixels or more, Contents sits in the left margin
  as a rail.
- At narrower widths, Contents sits in a bottom bar. The bar links to `#toc`,
  and CSS uses `:target` to open the list as a sheet.

If the browser supports scroll-driven animations, both layouts show a reading
meter that fills in 20 steps on a scroll timeline. The rail shows the percentage
next to the meter.

If the browser supports `:target-current`, as Chrome and Edge do, Contents
marks the current heading. The bottom bar shows that heading when one is
current. The rail expands the level-three headings for the current level-two
section or the section with keyboard focus. Without `:target-current`, the bar
reads **Contents**, and the rail lists all headings without marking the current
one.

## Dither and frames

Visual cues report data, not just decoration. The colophon identifies the
post's source file and, when available, the last substantive commit and the
file's history. The footer labels the build and its size figures.

An offset dotted shadow marks the boxes that the site draws. The following
table lists them by page:

| Page | Boxes |
| --- | --- |
| Home | Search (Filter without search), Posts |
| 404 | 404, Posts |
| Post | Colophon |
| About | Projects, This site |
| Feeds | Subscribe, Feeds I read |

Contents and Markdown elements such as code windows, callouts, and figures
don't have the shadow. Box shadows and empty meter cells use foreground ink
(`--fg`) at 2 of 16 cells. The filled meter uses 8 of 16 cells in the standard
color schemes. The favicon keeps a denser checker because the box tile leaves
too few dots at 16 pixels.

Frames and rules use 1-pixel lines. The color distinguishes their roles:

- `--fg` frames code windows, callouts, dithered boxes, the filter menu list,
  and the skip link. It also marks the rules under code title bars and the
  search input row.
- `--ctl` marks the Contents sheet's frame and the heading tree. This middle
  tone meets 3:1 against the page background for control boundaries. See
  [WCAG 1.4.11: Non-text Contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html).
- `--edge` marks lighter rules and dividers.

Where a box replaces a 2-pixel frame with a 1-pixel frame, an extra pixel of
padding preserves the inset. The standard focus ring is 2 pixels wide. For
keyboard-visible focus in the search input, the search row thickens its bottom
rule to 2 pixels and takes away 1 pixel of padding so nothing shifts. The row
acts as the input's box, so the rule takes the place of a ring in standard
colors.

Box labels use sentence case and the page's type, with the label set into the
frame's top edge. Search puts its shortcut at the right of that edge in the
machine face. Contents instead uses spaced capitals in the machine face to
identify a control rather than a box in the text. The header brand also uses
capitals.

## Navigation markers and motion

Each navigation link has an 8-pixel square marker. In
[`main.css`](../assets/css/main.css), `--tile` defines the 4 × 4 dither tile,
`--m` stacks eight copies as a mask, and `--lv` selects the coverage. The
layers shift onto distinct cells to give a ladder from 2 to 16 filled cells.
The reading meter in [`post.css`](../assets/css/post.css) uses the same tile
with `--p2` and `--pr` for its two densities.

The marker uses the following states:

| Link state | Marker |
| --- | --- |
| Inactive | Hidden |
| Hover | 8 of 16 cells |
| Keyboard focus | 16 of 16 cells and a separate 2-pixel focus ring |
| Current page, or Posts while reading a post | 16 of 16 cells, unchanged by hover or focus |

The marker stays in foreground ink. On unmarked links it steps in over 260
milliseconds and steps out over 130 milliseconds. Reduced motion shows the end
states at once. In forced colors, underlines replace the mask: 1 pixel for
hover and focus, and 3 pixels for a marked link.

With browser support and no reduced-motion preference, links between site
pages cross-fade in 160 milliseconds. The `@view-transition` rule does this
without JavaScript. Otherwise, the browser switches pages without a fade.

## Color and accessibility

The navigation, focus ring, current Contents row, search prompt, and commit
hash use foreground ink or muted colors. Orange appears in code strings,
search matches, and text selection, not in the navigation or controls.

The design targets [WCAG 2.2 AA](https://www.w3.org/TR/WCAG22/). It provides
keyboard and screen-reader paths, and it uses a visible 2-pixel ink focus ring
by default. The ring exceeds 3:1 contrast against both the page and code
backgrounds in both color schemes. The CSS uses units that follow the browser's
font size and has rules for reduced motion, forced colors, and print.

## CSS and templates

The [style partial](../layouts/_partials/head/styles.html) concatenates,
minifies, and inlines only the CSS that the page type needs, in this order:

| Page type | Files after `main.css` |
| --- | --- |
| Home | `posts-card.css`, `home.css`, and `home-filters.css` (a Hugo template) |
| 404 | `posts-card.css` |
| Post | `prose.css` and `post.css` |
| Other content page | `prose.css` and `pages.css` |

Cascade layers set precedence without requiring more specific selectors. The
layer order is base, layout, components, utilities, and print. `main.css`
centralizes the light and dark palette in `light-dark()` tokens. Print forces
the light scheme.

The following table maps the shared layout files:

| Path | Purpose |
| --- | --- |
| [`layouts/baseof.html`](../layouts/baseof.html) | Provides the shared page shell. Redirects use a separate template. |
| [`layouts/home.html`](../layouts/home.html), [`layouts/page.html`](../layouts/page.html), [`layouts/about.html`](../layouts/about.html), and [`layouts/feeds.html`](../layouts/feeds.html) | Fill the shell for the home page, posts and other default pages, About, and Feeds. |
| [`layouts/_partials/`](../layouts/_partials/) | Shares the header, footer, Contents, colophon, and social card. The `head/` directory groups head helpers. Other helpers return values: `posts.html` returns the post collection, `tag-slug.html` returns a tag slug, and `origin.html` returns update metadata. |
| [`data/projects.toml`](../data/projects.toml) and [`data/blogroll.toml`](../data/blogroll.toml) | Supply the Projects and Feeds I read lists. |

## Find the redesign notes

The redesign's working notes, including the design labs, options considered,
and build log, are in Git history. To find them, run:

```sh
git log --all -- docs/design/HANDOVER.md
```
