# 2026 Film Log 

A lightweight, static film diary showcasing all **67 movies** watched in 2026, styled with a pink-and-white cinema ticket-stub aesthetic.

**View the live site:** Click the website link in the **About** section of this repository (top-right on desktop, or under the repo description on mobile).

Built automatically with Python and deployed via GitHub Actions and Vercel.

## ✨ Features

* **Automated Poster & Year Fetching:** Uses the public IMDb suggestion endpoint with manual overrides for exact title/year matches and alternate spellings.
* **Local Caching (`cache.json`):** Stores fetched metadata so rebuilds stay fast and avoid redundant API calls.
* **Interactive & Mobile-Friendly:**
  * Live search bar
  * **All / Rewatches** filter pills
  * **Pick a reel** random movie highlighter
  * Tap-to-view poster modal
  * Floating back-to-top button
* **Zero External Python Dependencies:** Uses only Python's standard library.
