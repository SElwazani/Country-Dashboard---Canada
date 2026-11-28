# 🇨🇦 Canada Economic Dashboard

A Streamlit dashboard showing the latest official releases for Canada's economy:

| Indicator | Source | Frequency |
|---|---|---|
| Real GDP (quarterly, annualized growth + y/y; monthly GDP m/m) | Statistics Canada | Quarterly / Monthly |
| CPI inflation (all-items, y/y) | Statistics Canada | Monthly |
| Unemployment rate & employment change (Labour Force Survey) | Statistics Canada | Monthly |
| USD/CAD exchange rate | Bank of Canada | Daily (business days) |

## Data sources (primary only)

- **Statistics Canada Web Data Service (WDS)** – https://www150.statcan.gc.ca/n1/en/type/data
  - Table 36-10-0104-01 – GDP, expenditure-based, quarterly (vector `v62305752`)
  - Table 36-10-0434-01 – GDP at basic prices, monthly (vector `v65201210`)
  - Table 18-10-0004-01 – Consumer Price Index (vector `v41690973`)
  - Table 14-10-0287-01 – Labour Force Survey (vectors `v2062815`, `v2062811`)
- **Bank of Canada Valet API** – https://www.bankofcanada.ca/valet/docs (series `FXUSDCAD`)

No API keys are required.

### About "real time"

Statistics Canada publishes GDP, CPI and labour data on a fixed schedule (monthly or quarterly), so the dashboard shows the **most recent official release** and refreshes automatically when a new one appears (cache: 1 hour). The Bank of Canada USD/CAD rate is a daily rate published once per business day (cache: 15 minutes). It is not an intraday market feed.

### Verifying series

The sidebar has a **"Series used"** panel that pulls the official series title from StatCan for each vector ID, so you can confirm each one matches what you expect. To change a series, edit the `VECTORS` dictionary at the top of `app.py`. You can find vector IDs on any StatCan data table page under "Add/Remove data → Vector".

## Run locally

```bash
git clone https://github.com/<your-username>/<your-repo>.git
cd <your-repo>
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

The app opens at http://localhost:8501.

## Deploy

1. Create a new GitHub repository and add `app.py`, `requirements.txt` and `README.md` to the root.
2. Commit and push to GitHub.
3. Go to https://share.streamlit.io and sign in with GitHub.
4. Click **Create app**, choose your repository and branch, and set the main file path to `app.py`.
5. Click **Deploy**. Streamlit Community Cloud installs `requirements.txt` and publishes the app at a public URL.

## Project structure

```
.
├── app.py             # Streamlit app
├── requirements.txt   # Python dependencies
└── README.md
```

## Notes

- Inflation y/y is calculated from the CPI index level (12-month change); growth rates for GDP are calculated from seasonally adjusted chained (2017) dollar levels.
- Quarterly GDP growth is shown as an annualized quarter-over-quarter rate, the headline convention used by Statistics Canada.
- The dashed line on the inflation chart is the Bank of Canada's 2% inflation target.
- Data are provided by Statistics Canada and the Bank of Canada under their respective open data licences; check their terms for redistribution.
