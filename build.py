import html
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

CACHE_FILE = "cache.json"
OUT_DIR = "dist"

# Exact Wikipedia article titles for ambiguous or tricky movies
WIKI_OVERRIDES = {
    "the rip": "The Rip (2026 film)",
    "coma": "Coma (1978 film)",
    "apocalyptico": "Apocalypto",
    "apocalypto": "Apocalypto",
    "within": "Within (2016 film)",
    "prahaar": "Prahaar (2026 film)",  # change to "Prahaar: The Final Attack" for 1991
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
    "spider-man: brand new day": "Spider-Man: Brand New Day",
    "lotr: the fellowship of the ring": "The Lord of the Rings: The Fellowship of the Ring",
    "lotr: the two towers": "The Lord of the Rings: The Two Towers",
    "lotr: the return of the king": "The Lord of the Rings: The Return of the King",
    "star wars: a new hope": "Star Wars (film)",
    "ocean's 11": "Ocean's Eleven (2001 film)",
    "ocean's 12": "Ocean's Twelve",
    "kingsmen: the secret service": "Kingsman: The Secret Service",
    "kingsmen: the golden circle": "Kingsman: The Golden Circle",
}

HEADERS = {
    "User-Agent": "FilmLog2026/1.1 (https://github.com/; educational static site builder)"
}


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


def fetch_json(url, retries=3):
    for attempt in range(retries):
        req = urllib.request.Request(url, headers=HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):
                wait = 2 * (attempt + 1)
                print(f"Rate limited ({e.code}), retrying in {wait}s...")
                time.sleep(wait)
            else:
                print(f"HTTP {e.code} for {url}")
                return {}
        except Exception as e:
            print(f"Error fetching {url}: {e}")
            time.sleep(1.5)
    return {}


def fetch_wikipedia(query):
    # 1. Search for the best matching Wikipedia page title
    s_url = (
        "https://en.wikipedia.org/w/api.php?"
        f"action=query&list=search&srsearch={urllib.parse.quote(query)}&format=json&srlimit=1"
    )
    s_data = fetch_json(s_url)
    hits = s_data.get("query", {}).get("search", [])
    if not hits:
        print(f"No search hit for: {query}")
        return {"year": "", "poster": ""}

    page_title = hits[0]["title"]
    time.sleep(0.35)

    # 2. Fetch thumbnail + short description via action=query (more reliable than REST in CI)
    p_url = (
        "https://en.wikipedia.org/w/api.php?"
        f"action=query&titles={urllib.parse.quote(page_title)}"
        "&prop=pageimages|description&piprop=thumbnail&pithumbsize=500&format=json"
    )
    p_data = fetch_json(p_url)
    pages = p_data.get("query", {}).get("pages", {})
    page = next(iter(pages.values()), {})

    poster = page.get("thumbnail", {}).get("source", "")
    desc = page.get("description", "")
    ym = re.search(r"\b(19\d{2}|20\d{2})\b", f"{page_title} {desc}")
    year = ym.group(1) if ym else ""

    print(f"Fetched: {query} -> {page_title} | poster={'OK' if poster else 'MISSING'}")
    return {"year": year, "poster": poster}


def build():
    os.makedirs(OUT_DIR, exist_ok=True)
    cache = {}
    if os.path.exists(CACHE_FILE):
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            cache = json.load(f)

    parsed = parse_movies()
    enriched = []

    for idx, item in enumerate(parsed, start=1):
        override = WIKI_OVERRIDES.get(item["key"])
        search_query = override if override else f"{item['title']} film"
        cache_key = search_query.lower()

        # Re-fetch if missing from cache OR previously saved with an empty poster
        if cache_key not in cache or not cache[cache_key].get("poster"):
            cache[cache_key] = fetch_wikipedia(search_query)
            time.sleep(0.4)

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
