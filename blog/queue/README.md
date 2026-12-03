# Scheduled journal queue

Place an approved, complete HTML article and its image in this queue, then add an entry to `manifest.json`.

The workflow checks this queue every Tuesday and Friday at 09:00 India Standard Time. Due articles are moved into `blog/`, added to the journal listing and sitemap, and committed to `main`, which triggers the site's deployment.

Required manifest fields:
- `slug`: final article filename ending in `.html`
- `file`: queued HTML file path, for example `blog/queue/example.html`
- `title`, `category`, `excerpt`, `image`, `alt`
- `publish_at`: ISO 8601 date/time with timezone, e.g. `2026-12-08T09:00:00+05:30`

Only add articles after review and approval. The publisher refuses to overwrite an existing article.
