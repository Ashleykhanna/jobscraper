"""Job board scraper: pulls listings from public APIs and writes them to CSV.

Sources:
- RemoteOK (https://remoteok.com/api) - official public JSON feed
- Hacker News "Who's Hiring" thread, via Algolia's public HN Search API

Usage:
    python3 scraper.py [--keyword PYTHON] [--out jobs.csv]
"""

import argparse
import csv
import sys
import time
from datetime import datetime, timezone

import requests

USER_AGENT = "job-board-scraper/1.0 (personal use)"
FIELDS = ["source", "title", "company", "location", "url", "posted_at", "tags"]


def fetch_remoteok(keyword: str | None) -> list[dict]:
    url = "https://remoteok.com/api"
    resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=20)
    resp.raise_for_status()
    data = resp.json()

    jobs = []
    for item in data:
        if not isinstance(item, dict) or "id" not in item:
            continue  # first element is a legal/metadata blob, not a job
        title = item.get("position", "")
        tags = ", ".join(item.get("tags", []))
        if keyword and keyword.lower() not in (title + " " + tags).lower():
            continue
        jobs.append({
            "source": "RemoteOK",
            "title": title,
            "company": item.get("company", ""),
            "location": item.get("location", "Remote"),
            "url": item.get("url", ""),
            "posted_at": item.get("date", ""),
            "tags": tags,
        })
    return jobs


def fetch_hn_whoishiring(keyword: str | None, max_results: int = 200) -> list[dict]:
    # Find the most recent "Who is Hiring?" thread by Ask HN author whoishiring
    search_url = "https://hn.algolia.com/api/v1/search_by_date"
    resp = requests.get(
        search_url,
        params={"tags": "story", "query": "Who is hiring"},
        headers={"User-Agent": USER_AGENT},
        timeout=20,
    )
    resp.raise_for_status()
    hits = resp.json().get("hits", [])
    thread = next((h for h in hits if h.get("author") == "whoishiring"), None)
    if not thread:
        return []

    story_id = thread["objectID"]
    comments_url = f"https://hn.algolia.com/api/v1/search_by_date"
    jobs = []
    page = 0
    while len(jobs) < max_results:
        resp = requests.get(
            comments_url,
            params={"tags": f"comment,story_{story_id}", "page": page, "hitsPerPage": 100},
            headers={"User-Agent": USER_AGENT},
            timeout=20,
        )
        resp.raise_for_status()
        data = resp.json()
        hits = data.get("hits", [])
        if not hits:
            break
        for hit in hits:
            text = hit.get("comment_text") or ""
            if not text:
                continue
            if keyword and keyword.lower() not in text.lower():
                continue
            first_line = text.split("<p>")[0].replace("\n", " ").strip()
            title = first_line[:140] if first_line else "(see full post)"
            jobs.append({
                "source": "HN Who's Hiring",
                "title": title,
                "company": "",
                "location": "",
                "url": f"https://news.ycombinator.com/item?id={hit['objectID']}",
                "posted_at": datetime.fromtimestamp(
                    hit.get("created_at_i", 0), tz=timezone.utc
                ).strftime("%Y-%m-%d"),
                "tags": "",
            })
            if len(jobs) >= max_results:
                break
        if page + 1 >= data.get("nbPages", 1):
            break
        page += 1
        time.sleep(0.2)
    return jobs


def write_csv(rows: list[dict], out_path: str) -> None:
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="Scrape job listings from public job board APIs.")
    parser.add_argument("--keyword", help="Filter listings containing this keyword (case-insensitive)")
    parser.add_argument("--out", default="jobs.csv", help="Output CSV path (default: jobs.csv)")
    parser.add_argument(
        "--sources",
        nargs="+",
        choices=["remoteok", "hn"],
        default=["remoteok", "hn"],
        help="Which sources to scrape (default: both)",
    )
    args = parser.parse_args()

    all_jobs: list[dict] = []
    if "remoteok" in args.sources:
        try:
            jobs = fetch_remoteok(args.keyword)
            print(f"RemoteOK: {len(jobs)} listings")
            all_jobs.extend(jobs)
        except requests.RequestException as e:
            print(f"RemoteOK fetch failed: {e}", file=sys.stderr)

    if "hn" in args.sources:
        try:
            jobs = fetch_hn_whoishiring(args.keyword)
            print(f"HN Who's Hiring: {len(jobs)} listings")
            all_jobs.extend(jobs)
        except requests.RequestException as e:
            print(f"HN fetch failed: {e}", file=sys.stderr)

    write_csv(all_jobs, args.out)
    print(f"Wrote {len(all_jobs)} total listings to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
