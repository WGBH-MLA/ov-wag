# Open Vault: Wagtail Docs

Documentation website for ov-wag, built with [Zensical](https://zensical.org/). This is a standalone project with its own `pyproject.toml`; run all commands from this folder.

## Dev

```sh
uv sync
uv run zensical serve
```

## Build

```sh
uv run zensical build --clean
```

The site is written to `site/`.

## Deploy

Pushes to `main` or `docs` build the site and deploy it to GitHub Pages via `.github/workflows/docs.yml`. The repository's Pages source must be set to "GitHub Actions".
