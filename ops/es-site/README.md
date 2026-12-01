# es.atlas.sumanrath.org

The Spanish IDEA Atlas has its own GitHub Pages site, so each language has its own 1 GB.
This folder holds the files for the repository **sumanrath87/idea-atlas-es**. That repository contains
only `.github/workflows/pages.yml` (copied from here) and a CNAME is written by the build.

How it works: the workflow checks out the public sumanrath87/idea-atlas repository, builds the whole atlas,
runs `build/split_es.py`, and publishes `site_es/`. It runs every Monday and by hand (Actions > Run workflow).
It cannot be started automatically by the English site without a personal access token; run it by hand after
a data update if Spanish pages should change sooner.

One-time setup:
1. In idea-atlas-es: Settings > Pages > Source: GitHub Actions. Custom domain: es.atlas.sumanrath.org. Enforce HTTPS.
2. DNS (DreamHost, sumanrath.org): CNAME record `es.atlas` -> `sumanrath87.github.io`.
3. Run the workflow once and check https://es.atlas.sumanrath.org/es/.
4. In idea-atlas: Settings > Secrets and variables > Actions > Variables: add `ATLAS_SPLIT_ES` = `yes`, then run
   "Publish atlas.sumanrath.org". The old /es/ addresses on the English site then forward to the Spanish site.
5. Search Console: add the property https://es.atlas.sumanrath.org/ (DNS verification covers it if the domain
   property sumanrath.org is verified) and submit https://es.atlas.sumanrath.org/sitemap.xml.
