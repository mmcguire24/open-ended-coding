# Site

Static site for this repository, in the same design as the Survey Gap Graph atlas. It shows the induced codebook (tree, term rules, governance log), the hypotheses, the verified papers and the rendered docs. No survey answer text is exported.

## Refresh and preview

```bash
python site/export.py          # writes site/data/site.json from committed docs and results
cd site && python -m http.server 8000
```

## Deploy

`.github/workflows/pages.yml` publishes `site/` on every push to `main` that touches `site/`. One-time setup in GitHub: **Settings → Pages → Build and deployment → Source: GitHub Actions**. Pages on a private repository needs a paid GitHub plan, and the published site is public either way.
