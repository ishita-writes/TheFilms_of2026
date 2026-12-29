import html
import json
import os
import re
import urllib.parse
import urllib.request

CACHE_FILE = "cache.json"
OUT_DIR = "dist"

# Helps Wikipedia pick the exact right movie page
WIKI_OVERRIDES = {
    "the rip": "The Rip (2026 film)",
    "coma": "Coma (1978 film)",
    "apocalyptico": "Apocalypto",
    "apocalypto": "Apocalypto",
    "within": "Within (2016 film)",
    "prahaar": "Prahaar (2026 film)",  # change to "Prahaar: The Final Attack" if 1991
    "john doe": "John Doe (2026 film)",
    "the crash": "The Crash (2026 film)",
    "f1": "F1 (film)",
    "sinners": "Sinners (2025 film)",
    "michael": "Michael (2026 film)",
    "knowing": "Knowing (film)",
    "twilight": "Twilight (2008 film)",
    "insomnia": "Insomnia (2002 film)",
    "desperado": "Desperado (film)",
    "troy": "Troy (film)",
    "tenet": "Tenet (film)",
    "the town": "The Town (2010 film)",
}

HEADERS = {"User-Agent": "MovieLog2026/1.0 (personal static site builder)"}


def parse_movies(path="movies.txt"):
    items = []
    with open(path, "r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line:
                continue
            m = re.match(r"^\d+\.\s*(.+)$", line)
            title_raw = m.group(1).strip() if m else line
            rewatch = bool(re.search(r"\(\s*rewatch\s*\)", title_raw, re.IGNORECASE))
            clean_title = re.sub(r"\(\s*rewatch\s*\)", "", title_raw, flags=re.IGNORECASE).strip()
            clean_title = clean_title.replace("’", "'")
            items.append({
                "title": clean_title,
                "key": clean_title.lower(),
                "rewatch": rewatch,
            })
    return items


def fetch_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_wikipedia(query):
    try:
        # 1. Search Wikipedia for the best matching page title
        s_url = (
            "https://en.wikipedia.org/w/api.php?"
            f"action=query&list=search&srsearch={urllib.parse.quote(query)}&format=json&srlimit=1"
        )
        s_data = fetch_json(s_url)
        hits = s_data.get("query", {}).get("search", [])
        if not hits:
            return {"year": "", "poster": ""}
        page_title = hits[0]["title"]

        # 2. Fetch summary + thumbnail via REST API
        rest_url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(page_title.replace(' ', '_'))}"
        summary = fetch_json(rest_url)

        poster = ""
        if "thumbnail" in summary and "source" in summary["thumbnail"]:
            poster = summary["thumbnail"]["source"]
        elif "originalimage" in summary and "source" in summary["originalimage"]:
            poster = summary["originalimage"]["source"]

        # Grab a 4-digit year from the short description or extract
        text = f"{summary.get('description', '')} {summary.get('extract', '')}"
        ym = re.search(r"\b(19\d{2}|20\d{2})\b", text)
        year = ym.group(1) if ym else ""

        return {"year": year, "poster": poster}
    except Exception:
        return {"year": "", "poster": ""}


def build():
    os.makedirs(OUT_DIR, exist_ok=True)
    cache = {}
    if os.path.exists(CACHE_FILE):
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            cache = json.load(f)

    parsed = parse_movies()
    enriched = []

    for idx, item in enumerate(parsed, start=1):
        search_query = WIKI_OVERRIDES.get(item["key"], f"{item['title']} film")
        cache_key = search_query.lower()

        if cache_key not in cache:
            cache[cache_key] = fetch_wikipedia(search_query)

        meta = cache[cache_key]
        enriched.append({
            "index": idx,
            "title": item["title"],
            "rewatch": item["rewatch"],
            "year": meta.get("year", ""),
            "poster": meta.get("poster", ""),
        })

    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f, indent=2, ensure_ascii=False)

    rewatch_count = sum(1 for m in enriched if m["rewatch"])
    cards_html = []
    for m in enriched:
        badge = '<span class="tag rewatch">Rewatch</span>' if m["rewatch"] else ""
        year_span = f'<span class="year">{html.escape(m["year"])}</span>' if m["year"] else ""
        if m["poster"]:
            poster_block = f'<img src="{html.escape(m["poster"])}" alt="{html.escape(m["title"])}" loading="lazy" />'
        else:
            poster_block = f'<div class="placeholder">{html.escape(m["title"])}</div>'

        cards_html.append(f"""
        <article class="card">
          <div class="poster-wrap">
            {poster_block}
            <span class="num">#{m["index"]}</span>
          </div>
          <div class="meta">
            <h2 class="title">{html.escape(m["title"])}</h2>
            <div class="sub">{year_span}{badge}</div>
          </div>
        </article>
        """)

    with open("template.html", "r", encoding="utf-8") as f:
        tpl = f.read()

    out_html = (
        tpl.replace("{{TOTAL_COUNT}}", str(len(enriched)))
        .replace("{{REWATCH_COUNT}}", str(rewatch_count))
        .replace("{{CARDS}}", "\n".join(cards_html))
    )

    with open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(out_html)


if __name__ == "__main__":
    build()
