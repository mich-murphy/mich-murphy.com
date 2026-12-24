<h1>
<picture>
  <source media="(max-width: 1150px)" srcset="docs/images/header-narrow.svg">
  <img src="docs/images/header.svg" alt="mich-murphy.com">
</picture>
</h1>

This is the source of [mich-murphy.com](https://mich-murphy.com/), where I write about my homelab and NixOS. Hugo builds it, and GitHub Pages hosts it.

## How it works

The following diagram shows how GitHub Actions publishes a push to `main`:

<picture>
  <source media="(max-width: 1150px)" srcset="docs/images/publish-narrow.svg">
  <img src="docs/images/publish.svg" alt="A push to main starts the Build and Lint jobs. When both pass, the Deploy job publishes to GitHub Pages.">
</picture>

**Figure 1.** GitHub Actions deploys the site only after Build and Lint both pass.

Pull requests run the same checks, but don't deploy.

The post-build check fails if a page's compressed HTML is over 13 KiB. The following diagram shows how the text of a post loads. Images load separately.

<picture>
  <source media="(max-width: 1150px)" srcset="docs/images/page-load-narrow.svg">
  <img src="docs/images/page-load.svg" alt="The first response holds the article and its styles. Text can use a fallback font until the web fonts arrive.">
</picture>

**Figure 2.** Styles are inside the page, so text can render without waiting for the fonts.

## Get started

Before you begin, install [Nix](https://nixos.org/) with flakes turned on. The flake pins the other tools.

1. Open the development shell:

   ```sh
   nix develop
   ```

1. Preview the site with live reload:

   ```sh
   hugo server
   ```

## Write a post

1. If the post needs images, [create it as a folder](docs/writing.md#add-images). Otherwise, run the following command. Replace `NAME` with the last part of the post's URL:

   ```sh
   hugo new content posts/NAME.md
   ```

1. Fill in `summary`. The build fails without it.
1. Before you push, run every check:

   ```sh
   scripts/check.sh
   ```

## Repository layout

The following table shows where to find the main files:

| Path | Contents |
| --- | --- |
| `content/` | Posts, and the home, About, and Feeds pages |
| `layouts/` | Hugo templates |
| `assets/` | Styles, the search script, and social card images |
| `static/` | Web fonts and icons |
| `data/` | The project and feed lists |
| `scripts/` | Build, check, and font tools |
| `tests/` | The tests that `scripts/check.sh` runs |

## Learn more

- [Design principles](docs/design.md)
- [Write a post with images](docs/writing.md)
- [Update Hugo and other tools](docs/maintenance.md)
- [Fonts and social cards](docs/assets.md)

## Get help

To ask a question or report a problem, [open an issue](https://github.com/mich-murphy/mich-murphy.com/issues).

## License

[GPL 3.0](LICENSE). The fonts use the [SIL Open Font License](static/fonts/LICENSE-Monaspace.txt).
