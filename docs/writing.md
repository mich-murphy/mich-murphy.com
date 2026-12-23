# Write and maintain posts

This page explains how to create posts, add images and links, and choose tags.
It also describes how Git history and rendered content feed the site metadata
and search index.

## Create a post

Post sources are in [`content/posts/`](../content/posts/). Separate files in
`content/` supply the [home page introduction](../content/_index.md),
[About page](../content/about.md), and [Feeds page](../content/feeds/index.md).

1. If the post needs images, use the command in [Add images](#add-images).
   Otherwise, run the following command from the repository root. Replace
   `POST_SLUG` with the last part of the post's URL:

   ```sh
   hugo new content posts/POST_SLUG.md
   ```

   Hugo uses [`archetypes/posts.md`](../archetypes/posts.md) to set the title
   from the content name and the date to today.

2. Fill in `summary` in the front matter. The build fails without it. The
   summary supplies description metadata for search engines and link previews.
   The site's own search uses [the search index](#search-index), not the summary.

3. Before you push, run the [local checks](maintenance.md#run-local-checks).

Each post gets structured data for search engines. The
[JSON-LD template](../layouts/_partials/head/jsonld.html) includes the title,
summary, dates, author, and social card.

## Add images

If a post needs images, start it as a page bundle instead of moving an existing
post. Hugo's Git info doesn't follow renames, so moving a post to a bundle
cuts its Git history for the colophon at the move.

To create a bundle, replace `POST_SLUG` with the post's URL slug and run:

```sh
hugo new content posts/POST_SLUG/index.md
```

Hugo puts the post in `content/posts/POST_SLUG/index.md`. Its URL is still
`/POST_SLUG/`. Put the image files beside the Markdown file and refer to each
image by filename. For example, use the following Markdown for a file named
`diagram.png`:

```markdown
![The network topology](diagram.png)
```

The [image hook](../layouts/_markup/render-image.html) sets width and height
when the image resource provides dimensions. It also sets lazy loading and
asynchronous decoding. The build fails in the following cases:

- The image has no alt text.
- The image URL is remote.
- Hugo can't find the image in the bundle or in `assets/`.
- The bundle contains `card.png`, which is reserved for the post's
  [social card](assets.md#social-cards).

## Link to site content

For a link to another page in the site, use its source path, such as
`/posts/POST_SLUG.md` for a standalone post or `/posts/POST_SLUG/index.md` for
a bundle. The [link hook](../layouts/_markup/render-link.html) resolves the
path to a page or resource and fails the build if it can't resolve a local
path. It passes links with a scheme, such as `https://`, through without
checking them. The [built-site link check](maintenance.md#run-local-checks)
checks internal links and fragments separately.

Use link text that identifies the destination. Avoid text such as “here”:
readers should understand each link even when they read it out of context.

Hugo's [`layouts/_markup/`](../layouts/_markup/) directory also contains render
hooks for headings, code blocks, and callouts.

## Choose tags

Choose tags whose slugs don't match `all`, `main`, `search-label`, or `y`
followed by four digits, such as `y2023`. The build rejects those slugs because
they would collide with element IDs on the home page.

## Mark bulk commits

The colophon uses the author date and hash of the most recent non-bulk commit
in the post's Git history. If no such commit is available, it uses the last
Zola-era commit recorded for the post in [`data/origin.toml`](../data/origin.toml).

If a commit only reformats or moves posts or adjusts links without changing
substance, mark it as bulk. Use one of the following methods:

- End the commit message with a `Bulk: true` trailer. The trailer survives a
  rebase even though the hash changes. The template recognizes a standalone
  `Bulk: true` line in the commit body, not just the last line.
- Add the commit's hash, or a prefix of at least seven characters, to
  `params.bulkCommits` in [`hugo.toml`](../hugo.toml).

If a pull request mixes bulk commits with substantive edits, merge or rebase
it instead of squashing it. A squash message that keeps a `Bulk: true` line
marks the whole squashed commit as bulk and hides the substantive edits from
the colophon.

The same source date supplies the sitemap's `lastmod` and the Atom entry's
`updated` date. The sitemap omits `lastmod` if it has no update date. Atom and
JSON-LD use the publication date when the update date is missing or earlier
than publication. [`layouts/home.atom.xml`](../layouts/home.atom.xml) and
[`layouts/term.atom.xml`](../layouts/term.atom.xml) produce the site and per-tag
feeds with the shared [Atom template](../layouts/_partials/feed.xml).

## Search index

The following diagram shows a reader's first search:

<picture>
  <source media="(max-width: 1150px)" srcset="images/site-search-narrow.svg">
  <img src="images/site-search.svg" alt="When a reader selects the search box, the browser requests search.json from GitHub Pages. The browser then filters the posts as the reader types, without the server.">
</picture>

**Figure 1.** The browser gets the index once, and then searches without the
server.

The [index template](../layouts/home.json.json) builds `/search.json`. It gets
text from each post's rendered HTML through the
[content-lines partial](../layouts/_partials/content-lines.html).
It extracts nonempty lines and groups them under the ID of the preceding or
matching level-two or level-three heading. The partial strips markup and
callout labels and extracts code and code-window paths. The colophon uses the
same extraction for its word count, excluding code-window lines.

The following files implement search and its fixture check:

| Path | Purpose |
| --- | --- |
| [`assets/js/search.js`](../assets/js/search.js) | Drives search on the home page. Hugo's `js.Build` bundles the search logic into it. |
| [`assets/js/search-core.js`](../assets/js/search-core.js) | Handles matching, scoring, and URL logic without accessing the DOM. |
| [`tests/search-index/run.sh`](../tests/search-index/run.sh) | Builds a fixture post and diffs its formatted index against [`tests/search-index/expected.json`](../tests/search-index/expected.json). |

If you deliberately change the search index format or extraction, run the
fixture update in the development shell and review the diff:

```sh
tests/search-index/run.sh --update
```
