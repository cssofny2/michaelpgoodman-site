# michaelpgoodman.com

Professional personal website for Michael P. Goodman, Rochester, NY.

## Deploy to Cloudflare Pages

1. Create a GitHub repository and add these files.
2. In Cloudflare, open **Workers & Pages → Create application → Pages → Connect to Git**.
3. Select the repository and production branch (`main`).
4. Build command: `none` for this plain static site.
5. Build output directory: `/` (or leave blank, depending on the Cloudflare UI).
6. Deploy the project.
7. In the Pages project, open **Custom domains → Set up a domain** and add `michaelpgoodman.com`.
8. Set the apex domain as canonical and redirect `www` to the apex if desired.

Run the post-deployment checks locally with `python -m pip install -r scripts/audit-requirements.txt` followed by `python audit_deployment.py`.

## Site structure

```
index.html                          Homepage: hero, capabilities, projects, process, about, résumé, contact
about/  services/  projects/        Inner pages (services hub + spokes, case study)
blog/                               Blog index and posts (/blog/<slug>/index.html)
media-kit/                          Printable media kit
photos/                             Photo gallery (on-site work and portraits)
sitemap.xml  robots.txt  _headers   Crawler files and Cloudflare headers
assets/site.css                     Design system (light + dark themes, responsive)
assets/michael-p-goodman-resume.pdf One-page résumé, linked from the site
assets/img/hero-bg.webp             Hero background illustration
assets/img/project-*.webp           Project section illustrations
assets/img/og-image.jpg             Social share preview image (homepage)
assets/og/og-<page>.webp            Per-page share cards, generated (see scripts/generate_og_images.py)
assets/img/michael-p-goodman-headshot-*   Professional headshot (AVIF/WebP/JPEG, 400/800/1200)
assets/img/photos/                  Work and portrait photos (WebP + JPEG, 400/800/1200; 2048 JPEG for press downloads; the brick-wall portrait tops out at its native 800 to avoid upscaling)
assets/tailwind.css                 Compiled Tailwind CSS used by services, case study, blog and Virtual Lab pages
assets/chrome.css                   Shared header and footer styles (all pages)
assets/vlab-core.js  vlab.js        SPHERE Virtual Lab feed: shared renderer + live GitHub loader
assets/data/vlab.json               Saved copy of the Virtual Lab feed (refreshed by the workflow below)
scripts/build_projects.py             Builds project pages; use `--check` to verify generated output
scripts/audit-requirements.txt        Dependencies for `audit_deployment.py`
scripts/vlab-snapshot.mjs             Rebuilds the saved Virtual Lab feed from GitHub (Node 18+)
.github/workflows/refresh-vlab.yml  Runs the snapshot every 6 hours and commits changes
.github/workflows/validate-site.yml  Checks generated pages and audit target validation on PRs
assets/img/mark.svg                 Monogram logo (source)
assets/img/mark-512.png             Rasterized logo
assets/img/favicon.ico              Favicon (16x16 + 32x32)
assets/img/apple-touch-icon.png     iOS home screen icon
```

Every page shares one header and one footer site map, styled by `assets/chrome.css` and fixed to the dark theme so the chrome is identical everywhere (Services, Virtual Lab, Case Study, Blog, About, Contact). The markup is generated from a single definition; when you add a page, update the nav and footer lists on every page together, add the page to `sitemap.xml`, and run an internal link audit.

The homepage and About page body content still follow the visitor's light/dark preference (`prefers-color-scheme`); there is no manual theme toggle.

## SPHERE Virtual Lab page (auto-updating)

`/projects/sphere-virtual-lab/` shows the version, release notes (from `CHANGELOG.md`) and recent commits of
[cssofny2/sphere-control-room-v2](https://github.com/cssofny2/sphere-control-room-v2) without any manual posting:

1. In the browser, `assets/vlab.js` reads `CHANGELOG.md` and `package.json` from `raw.githubusercontent.com` and commits from the GitHub API, caches the result for 15 minutes in `sessionStorage`, and re-renders the page.
2. The same renderer pre-renders a saved copy into the HTML (for search engines, no-JavaScript visitors and GitHub outages). `.github/workflows/refresh-vlab.yml` refreshes that copy every 6 hours and commits only when something changed, which triggers a normal Cloudflare Pages deploy.

To keep the feed useful, keep the app repository's `CHANGELOG.md` in the existing Keep-a-Changelog style (`## [x.y.z] - YYYY-MM-DD`, `### Added/Changed/Fixed`, `- bullets`). Manual refresh: `node scripts/vlab-snapshot.mjs`.

## Customize next

- Expand the project case studies with measured outcomes, diagrams, screenshots, and repository links.
- Add a privacy-conscious analytics tool and submit the sitemap to Google Search Console.

The current version uses only static HTML and CSS, so it does not require a server, database, build pipeline, or backend.
