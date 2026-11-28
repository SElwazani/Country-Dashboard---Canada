
# Canada Economy Dashboard

A Streamlit dashboard for Canada's latest published GDP, inflation, employment, and USD/CAD exchange-rate data. It retrieves data directly from Statistics Canada and the Bank of Canada.

## Files

- `app.py` — Streamlit application.
- `requirements.txt` — Python dependencies.
- `README.md` — Setup and deployment guide.

## Indicators and Official Sources

| Indicator | Source | Series / Table | Frequency |
|---|---|---|---|
| GDP | Statistics Canada | [36-10-0434-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610043401) | Monthly |
| CPI / Inflation | Statistics Canada | [18-10-0004-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810000401) | Monthly |
| Employment | Statistics Canada | [14-10-0287-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1410028701) | Monthly |
| USD/CAD | Bank of Canada | [Valet series FXUSDCAD](https://www.bankofcanada.ca/valet/observations/FXUSDCAD/json?recent=400) | Daily |

All economic observations are fetched from primary-source public APIs/downloads. No social-media or secondary-news data feeds are used.

## Run Locally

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

## Publish Through GitHub and Streamlit Community Cloud

1. Create a new repository on GitHub.
2. Add `app.py`, `requirements.txt`, and `README.md` to the repository root.
3. Commit and push the files.
4. Sign in to [Streamlit Community Cloud](https://share.streamlit.io/) using GitHub.
5. Select **Create app**, choose the repository and branch, and set the main file path to `app.py`.
6. Deploy. Streamlit installs the packages listed in `requirements.txt`.

The app does not require API keys or secrets.

## Refresh and Data Timing

- Statistics Canada tables are downloaded as zipped CSV files. The app selects the newest available reference period in each table.
- The Bank of Canada Valet API provides daily observations for `FXUSDCAD`.
- Results are cached for one hour to reduce load on public services. Use **Refresh data now** in the sidebar to clear the cache and request new data.
- GDP, CPI, and employment are released monthly, not continuously. A fresh dashboard refresh does not create a new economic observation before the responsible agency publishes one.
- Government datasets can be revised. The app displays the latest values returned by the source at the time of retrieval.

## Definitions and Calculations

- **GDP:** All industries, seasonally adjusted at annual rates, chained 2017 dollars. The source reports millions of dollars; the headline card converts this to billions. Month-over-month growth is calculated from the published monthly series.
- **Inflation:** 12-month percentage change in the all-items CPI index. The CPI table is not seasonally adjusted.
- **Employment:** Total gender, age 15 years and over, estimate, seasonally adjusted; displayed in thousands of persons. The monthly change is the difference from the preceding observation.
- **USD/CAD:** Bank of Canada `FXUSDCAD`, quoted as Canadian dollars per one US dollar. The latest daily observation is displayed.

## Notes

The app includes error handling for individual sources: if one public endpoint is unavailable or a table's dimensions change, the other indicators can still load. Check the relevant source table if a filter warning appears after an upstream Statistics Canada table revision.

This project is an informational dashboard, not investment advice.
