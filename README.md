# Job Board Scraper

Pulls job listings from public job board APIs and writes them to a CSV file.

## Sources

- **RemoteOK** — official public JSON feed (`https://remoteok.com/api`)
- **Hacker News "Who's Hiring"** — latest monthly thread, fetched via Algolia's public HN Search API

Both sources are public, official APIs — no scraping of HTML or authentication required.

## Setup

Requires Python 3.10+ and the `requests` package:

```bash
pip install requests
```

## Usage

```bash
python3 scraper.py
```
## Output

CSV with columns:

```
source, title, company, location, url, posted_at, tags
```
