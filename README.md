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

## Customize next

- Replace the placeholder GitHub URL if a different profile should be used.
- Add a résumé PDF at `/assets/michael-p-goodman-resume.pdf` and link it from the navigation.
- Add a professional headshot and Open Graph image.
- Expand the project case studies with measured outcomes, diagrams, screenshots, and repository links.
- Add a privacy-conscious analytics tool and submit the sitemap to Google Search Console.

The current version uses only static HTML and CSS, so it does not require a server, database, build pipeline, or backend.
