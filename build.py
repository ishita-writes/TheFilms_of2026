import html
import json
import os
import re
import urllib.parse
import urllib.request

API_KEY = os.environ.get("TMDB_API_KEY", "").strip()
CACHE_FILE = "cache.json"
OUT_DIR = "dist"

TMDB_OVERRIDES = {
    "the rip": {"query": "The Rip", "year": "2026"},
    "coma": {"query": "Coma", "year": "1978"},
    "within": {"query": "Within", "year": "2016"},
    "prahaar": {"query": "Prahaar", "year": "2026"},
    "john doe": {"query": "John Doe", "year": "2026"},
    "the crash": {"query": "The Crash", "year": "2026"},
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


def fetch_tmdb(query, year=None):
    if not API_KEY:
        return {"year": str(year or ""), "poster": ""}
    q = urllib.parse.quote(query)
    year_param = f"&year={urllib.parse.quote(str(year))}" if year else ""
    url = f"https://api.themoviedb.org/3/search/movie?api_key={API_KEY}&query={q}{year_param}"
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            results = data.get("results") or []
            if not results:
                return {"year": str(year or ""), "poster": ""}
            top = results[0]
            release_date = top.get("release_date") or ""
            rel_year = release_date[:4] if len(release_date) >= 4 else str(year or "")
            poster_path = top.get("poster_path")
            poster_url = f"https://image.tmdb.org/t/p/w500{poster_path}" if poster_path else ""
            return {"year": rel_year, "poster": poster_url}
    except Exception:
        return {"year": str(year or ""), "poster": ""}


def build():
    os.makedirs(OUT_DIR, exist_ok=True)
    cache = {}
    if os.path.exists(CACHE_FILE):
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            cache = json.load(f)

    parsed = parse_movies()
    enriched = []

    for idx, item in enumerate(parsed, start=1):
        override = TMDB_OVERRIDES.get(item["key"], {})
        search_query = override.get("query", item["title"])
        search_year = override.get("year")
        cache_key = f"{search_query.lower()}|{search_year or ''}"

        if cache_key not in cache:
            cache[cache_key] = fetch_tmdb(search_query, search_year)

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
