# Submission Checklist — Zippto Night Owl

## 1. "What you built, in 3 lines" (559 / 600 characters — paste into portal)

> Built a deterministic ETL pipeline (340,249 raw -> 316,981 clean orders), 12 portable SQL queries, unified Midnight Slate Power BI (.pbip) & Streamlit dashboards (4 filters, 6 KPIs, local Ask-the-Data chat), and a 1-page CFO memo with AI judgment log. Fixed 3,702 duplicates, 102,224 UTC rows (12,071 flip Night/Day!), 13 city aliases & 1,461 mis-stamped refunds. Finding: Night loses -INR 6.32L due to fixed store costs & free delivery (novelty decayed +36.6% -> -0.03%, p=0.002). Ending waiver + 4->2 hubs in Gur/Hyd flips +INR 46.8L/yr; 4-wk forecast MAPE 4.61%.

*(Exact length: **559 characters**, under the 600-character limit.)*

---

## 2. Links to Publish Before Sun 27 Dec, 11:59 PM IST

- [ ] **Public GitHub Repo** (created after 21 Dec, 12 AM):
  1. `git init && git add . && git commit -m "Zippto Night Owl analysis, SQL, dashboard, and CFO memo"`
  2. Create a **public** repo on GitHub (e.g., `zippto-night-owl-analysis`) and push `main`.
  3. Confirm `data/parquet/` (~15 MB), `sql/`, `outputs/`, `notebooks/`, `reports/`, `app.py`, `requirements.txt`, and `README.md` are visible publicly.
  *(Note: `orders.csv` is 34.6 MB — under GitHub's 100 MB limit, or you may add `orders.csv` to `.gitignore` and link the original CloudFront URL in README.)*
- [ ] **Live Dashboard Link** (must open without login):
  1. Go to https://share.streamlit.io → **New app** → pick your public GitHub repo → Main file path: `app.py`.
  2. Wait ~2 minutes for build → open the URL in an **incognito window** to verify zero login required.
- [ ] **Report Link** (must open without login — anyone with link can view):
  - Option A (fastest): Open `reports/cfo_memo.html` in Chrome/Edge → `Ctrl+P` → **Save as PDF** → upload to Google Drive (set sharing to *"Anyone with the link can view"*).
  - Option B: Import `reports/cfo_memo.md` into Notion or Google Docs → embed charts from `outputs/figures/` → set sharing to *"Anyone with the link can view"*.
- [ ] Check the confirmation checkbox and **submit before 11:59 PM IST on Sun 27 Dec** (links lock once submitted).
