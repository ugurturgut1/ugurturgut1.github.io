"""Refresh _data/ctftime.json from Hackchester's CTFtime team page.

Run by .github/workflows/ctftime.yml. Uses only the standard library.
If CTFtime can't be reached or the page can't be read, the data file is left alone.
"""
import html
import json
import re
import sys
import urllib.request
from datetime import datetime, timezone

TEAM_URL = "https://ctftime.org/team/358850"
DATA_FILE = "_data/ctftime.json"


def text(fragment):
    """Strip tags and squash whitespace."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", fragment))).strip()


def parse(page):
    years = []
    # Each year is a tab pane: <div class="tab-pane ..." id="rating_2026"> ... </table>
    for m in re.finditer(r'<div class="tab-pane[^"]*" id="rating_(\d{4})">(.*?)</table>', page, re.S):
        year, body = m.group(1), m.group(2)
        summary = text(body.split("<table", 1)[0])
        overall = re.search(r"place:\s*(\d+)\s*with\s*([\d.]+)", summary)
        country = re.search(r"Country place:\s*(\d+)", summary)
        events = []
        rows = re.findall(r'<td class="place">\s*(\d+)\s*</td>\s*<td>(.*?)</td>\s*<td>(.*?)</td>\s*<td>(.*?)</td>', body, re.S)
        for place, event_cell, ctf_points, rating_points in rows:
            link = re.search(r'href="(/event/\d+)"', event_cell)
            events.append({
                "place": place,
                "event": text(event_cell),
                "url": "https://ctftime.org" + link.group(1) if link else "",
                "ctf_points": text(ctf_points),
                "rating_points": text(rating_points),
            })
        years.append({
            "year": year,
            "place": overall.group(1) if overall else "",
            "points": overall.group(2) if overall else "",
            "country_place": country.group(1) if country else "",
            "events": events,
        })
    return years


def main():
    request = urllib.request.Request(TEAM_URL, headers={
        "User-Agent": "Mozilla/5.0 (ugurturgut1.github.io CTFtime sync; once every few hours)"})
    try:
        page = urllib.request.urlopen(request, timeout=30).read().decode("utf-8", "replace")
    except Exception as error:
        print(f"Could not fetch CTFtime, keeping the current data: {error}")
        return 0

    years = parse(page)
    if not years or not any(y["events"] for y in years):
        print("Could not read any results from the page, keeping the current data.")
        return 0

    try:
        with open(DATA_FILE) as f:
            current = json.load(f)
    except (OSError, ValueError):
        current = {}

    if current.get("years") == years:
        print("No changes on CTFtime.")
        return 0

    with open(DATA_FILE, "w") as f:
        json.dump({"source": TEAM_URL,
                   "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                   "years": years}, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"Updated {DATA_FILE}: " + ", ".join(f"{y['year']} ({len(y['events'])} events)" for y in years))
    return 0


if __name__ == "__main__":
    sys.exit(main())
