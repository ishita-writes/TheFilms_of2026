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

# Locks in the exact movie version using title + year hint
IMDB_OVERRIDES = {
    "the rip": {"query": "The Rip", "year": "2026"},
    "the gentleman": {"query": "The Gentlemen", "year": "2019"},
    "wuthering heights": {"query": "Wuthering Heights", "year": "2026"},
    "dhurandar": {"query": "Dhurandhar", "year": "2025"},
    "dhurandar 2": {"query": "Dhurandhar 2", "year": "2026"},
    "project hail mary": {"query": "Project Hail Mary", "year": "2026"},
    "spider-man: brand new day": {"query": "Spider-Man: Brand New Day", "year": "2026"},
    "the devil wears prada 2": {"query": "The Devil Wears Prada 2", "year": "2026"},
    "he-man: masters of the universe": {"query": "Masters of the Universe", "year": "2026"},
    "in the heart of the sea": {"query": "In the Heart of the Sea", "year": "2015"},
    "a toxic love story": {"query": "A Toxic Love Story", "year": "2026"},
    "a toix love story": {"query": "A Toxic Love Story", "year": "2026"},
    "coma": {"query": "Coma", "year": "1978"},
    "apocalyptico": {"query": "Apocalypto", "year": "2006"},
    "apocalypto": {"query": "Apocalypto", "year": "2006"},
    "within": {"query": "Within", "year": "2016"},
    "prahaar": {"query": "Prahaar", "year": "2026"},
    "john doe": {"query": "John Doe", "year": "2026"},
    "the crash": {"query": "The Crash", "year": "2026"},
    "f1": {"query": "F1", "year": "2025"},
    "sinners": {"query": "Sinners", "year": "2025"},
    "michael": {"query": "Michael", "year": "2026"},
    "knowing": {"query": "Knowing", "year": "2009"},
    "twilight": {"query": "Twilight", "year": "2008"},
    "insomnia": {"query": "Insomnia", "year": "2002"},
    "desperado": {"query": "Desperado", "year": "1995"},
    "troy": {"query": "Troy", "year": "2004"},
    "tenet": {"query": "Tenet", "year": "2020"},
    "the town": {"query": "The Town", "year": "2010"},
    "ocean's 11": {"query": "Ocean's Eleven", "year": "2001"},
    "ocean's 12": {"query": "Ocean's Twelve", "year": "2004"},
    "kingsmen: the secret service": {"query": "Kingsman: The Secret Service", "year": "2014"},
    "kingsmen: the golden circle": {"query": "Kingsman: The Golden Circle", "year": "2017"},
    "lotr: the fellowship of the ring": {"query": "The Lord of the Rings: The Fellowship of the Ring", "year": "2001"},
    "lotr: the two towers": {"query": "The Lord of the Rings: The Two Towers", "year": "2002"},
    "lotr: the return of the king": {"query": "The Lord of the Rings: The Return of the King", "year": "2003"},
    "star wars: a new hope": {"query": "Star Wars", "year": "1977"},
    "x-men (2000)": {"query": "X-Men", "year": "2000"},
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json",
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
            with urllib.request.urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):
                time.sleep(1.5 * (attempt + 1))
            else:
                print(f"HTTP {e.code} for {url}")
                return {}
        except Exception as e:
            print(f"Error fetching {url}: {e}")
            time.sleep(1)
    return {}


def fetch_imdb(query, year=None):
    q = urllib.parse.quote(query.lower())
    url = f"https://v3.sg.media-imdb.com/suggestion/x/{q}.json"
    data = fetch_json(url)
    results = data.get("d") or []
    if not results:
        return {"year": str(year or ""), "poster": ""}

    # Keep only entries that actually have an image URL
    candidates = [r for r in results if r.get("i", {}).get("imageUrl")]
    if not candidates:
        return {"year": str(year or ""), "poster": ""}

    chosen = candidates[0]
    if year:
        for r in candidates:
            if str(r.get("y", "")) == str(year):
                chosen = r
                break

    poster = chosen.get("i", {}).get("imageUrl", "")
    rel_year = str(chosen.get("y", year or ""))
    return {"year": rel_year, "poster": poster}


def build():
    os.makedirs(OUT_DIR, exist_ok=True)
    cache = {}
    if os.path.exists(CACHE_FILE):
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            cache = json.load(f)

    parsed = parse_movies()
    enriched = []

    for idx, item in enumerate(parsed, start=1):
        override = IMDB_OVERRIDES.get(item["key"], {})
        search_query = override.get("query", item["title"])
        search_year = override.get("year")
        cache_key = f"imdb:{search_query.lower()}|{search_year or ''}"

        if cache_key not in cache or not cache[cache_key].get("poster"):
            cache[cache_key] = fetch_imdb(search_query, search_year)
            status = "OK" if cache[cache_key].get("poster") else "MISSING"
            print(f"#{idx} {item['title']} -> {status}")
            time.sleep(0.15)

        meta = cache[cache_key]
        enriched.append({
            "index": idx,
            "title": item["title"],
            "rewatch": item["rewatch"],
            "year": meta.get("year") or (search_year or ""),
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
