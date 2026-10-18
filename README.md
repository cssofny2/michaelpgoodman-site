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

## Site structure

```
index.html                          Homepage: hero, capabilities, projects, process, about, résumé, contact
about/  services/  projects/        Inner pages (services hub + spokes, case study)
blog/                               Blog index and posts (/blog/<slug>/index.html)
media-kit/                          Printable media kit
sitemap.xml  robots.txt  _headers   Crawler files and Cloudflare headers
assets/site.css                     Design system (light + dark themes, responsive)
assets/michael-p-goodman-resume.pdf One-page résumé, linked from the site
assets/img/hero-bg.webp             Hero background illustration
assets/img/project-*.webp           Project section illustrations
assets/img/og-image.jpg             Social share preview image
assets/img/michael-p-goodman-headshot-*   Professional headshot (AVIF/WebP/JPEG, 400/800/1200)
assets/tailwind.css                 Compiled Tailwind CSS used by services, case study and blog pages
assets/img/mark.svg                 Monogram logo (source)
assets/img/mark-512.png             Rasterized logo
assets/img/favicon.ico              Favicon (16x16 + 32x32)
assets/img/apple-touch-icon.png     iOS home screen icon
```

Every page shares the same primary navigation (Services, Case Study, Blog, About, Contact) and the same footer site map. When you add a page or post, add it to the footer site map on all pages and to `sitemap.xml`.

The homepage and About page include a light/dark theme toggle (auto-detects `prefers-color-scheme`, remembers the user's choice) and is fully responsive down to mobile widths.

## Customize next

- Expand the project case studies with measured outcomes, diagrams, screenshots, and repository links.
- Add a privacy-conscious analytics tool and submit the sitemap to Google Search Console.

The current version uses only static HTML and CSS, so it does not require a server, database, build pipeline, or backend.
