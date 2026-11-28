# Canada Economy Dashboard

A Streamlit dashboard for Canada's latest published GDP, inflation, employment, and USD/CAD exchange-rate data. It retrieves data directly from Statistics Canada and the Bank of Canada.

## Files

- `app.py` — Streamlit application.
- `requirements.txt` — Python dependencies.
- `README.md` — this setup guide.

## Indicators and official sources

| Indicator | Source | Series / table | Frequency |
|---|---|---|---|
| GDP | Statistics Canada | [36-10-0434-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610043401) | Monthly |
| CPI / inflation | Statistics Canada | [18-10-0004-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810000401) | Monthly |
| Employment | Statistics Canada | [14-10-0287-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1410028701) | Monthly |
| USD/CAD | Bank of Canada | [Valet series FXUSDCAD](https://www.bankofcanada.ca/valet/observations/FXUSDCAD/json?recent=400) | Daily |

All economic observations are fetched from primary-source public APIs and downloads. No social-media or secondary-news data feeds are used.

## Run locally

Python 3.10 or newer is recommended.

```bash
git clone https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
cd YOUR-REPOSITORY
python -m venv .venv

# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
# .venv\Scripts\Activate.ps1

pip install -r requirements.txt
streamlit run app.py
```

Streamlit will print a local URL, usually `http://localhost:8501`.

## Publish through GitHub and Streamlit Community Cloud

1. Create a new repository on GitHub.
2. Add `app.py`, `requirements.txt`, and `README.md` to the repository root.
3. Commit and push the files.
4. Sign in to [Streamlit Community Cloud](https://share.streamlit.io/) using GitHub.
5. Select **Create app**, choose the repository and branch, and set the main file path to `app.py`.
6. Deploy. Streamlit installs the packages listed in `requirements.txt`.

The app does not require API keys or secrets.

## Refresh and data timing

- Statistics Canada tables are downloaded as zipped CSV files. The app selects the newest available reference period in each table
