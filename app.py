Canada Economy Dashboard
Data sources: Statistics Canada and Bank of Canada.
Run locally: streamlit run app.py
"""

from __future__ import annotations

import io
import zipfile
from datetime import datetime, timezone
from typing import Iterable

import pandas as pd
import plotly.express as px
import requests
import streamlit as st

st.set_page_config(
    page_title="Canada Economy Dashboard",
    page_icon="🇨🇦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Official Statistics Canada downloadable full-table CSV archives.
STATCAN_TABLES = {
    "gdp": {
        "id": "36100434",
        "name": "Gross domestic product (GDP) at basic prices, by industry, monthly",
        "url": "https://www150.statcan.gc.ca/n1/tbl/csv/36100434-eng.zip",
        "source": "https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610043401",
    },
    "cpi": {
        "id": "18100004",
        "name": "Consumer Price Index, monthly, not seasonally adjusted",
        "url": "https://www150.statcan.gc.ca/n1/tbl/csv/18100004-eng.zip",
        "source": "https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810000401",
    },
    "labour": {
        "id": "14100287",
        "name": "Labour force characteristics, monthly, seasonally adjusted and trend-cycle",
        "url": "https://www150.statcan.gc.ca/n1/tbl/csv/14100287-eng.zip",
        "source": "https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1410028701",
    },
}

BOC_SERIES = "FXUSDCAD"
BOC_URL = (
    f"https://www.bankofcanada.ca/valet/observations/"
    f"{BOC_SERIES}/json?recent=400"
)
BOC_SOURCE = "https://www.bankofcanada.ca/valet/docs"

HEADERS = {
    "User-Agent": "CanadaEconomyDashboard/1.0 (Streamlit; public economic data)"
}


def normalized(value: object) -> str:
    """Normalize dimension labels for robust matching."""
    return " ".join(str(value).strip().lower().replace("_", " ").split())


def find_column(df: pd.DataFrame, candidates: Iterable[str]) -> str | None:
    """Find a column by normalized exact name, then by substring."""
    lookup = {normalized(c): c for c in df.columns}
    for candidate in candidates:
        if normalized(candidate) in lookup:
            return lookup[normalized(candidate)]
    for candidate in candidates:
        needle = normalized(candidate)
        for norm_name, original in lookup.items():
            if needle in norm_name:
                return original
    return None


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_statcan_table(url: str) -> pd.DataFrame:
    """Download and parse Statistics Canada's zipped full-table CSV."""
    response = requests.get(url, headers=HEADERS, timeout=90)
    response.raise_for_status()

    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        csv_names = [n for n in archive.namelist() if n.lower().endswith(".csv")]
        if not csv_names:
            raise ValueError("The Statistics Canada archive did not contain a CSV file.")
        # Full-table archive contains one data CSV and sometimes metadata files.
        data_name = next(
            (n for n in csv_names if "meta" not in n.lower()),
            csv_names[0],
        )
        with archive.open(data_name) as csv_file:
            df = pd.read_csv(csv_file, low_memory=False)

    if "VALUE" not in df.columns or "REF_DATE" not in df.columns:
        raise ValueError("Unexpected Statistics Canada CSV structure.")
    df["VALUE"] = pd.to_numeric(df["VALUE"], errors="coerce")
    df["REF_DATE"] = pd.to_datetime(df["REF_DATE"], errors="coerce")
    return df.dropna(subset=["VALUE", "REF_DATE"])


def filter_dimension(
    df: pd.DataFrame,
    candidates: Iterable[str],
    desired: str | Iterable[str],
    *,
    required: bool = True,
) -> pd.DataFrame:
    """Filter a table dimension using case-insensitive exact/partial matches."""
    col = find_column(df, candidates)
    if col is None:
        if required:
            raise ValueError(f"Could not identify table dimension: {list(candidates)}")
        return df

    desired_values = [desired] if isinstance(desired, str) else list(desired)
    series = df[col].astype(str).map(normalized)
    matches = pd.Series(False, index=df.index)
    for value in desired_values:
        target = normalized(value)
        matches |= series.eq(target) | series.str.contains(target, regex=False)
    filtered = df.loc[matches].copy()

    if filtered.empty and required:
        available = sorted(df[col].dropna().astype(str).unique().tolist())
        sample = ", ".join(available[:12])
        raise ValueError(
            f"No rows matched {desired_values!r} in '{col}'. "
            f"Available examples: {sample}"
        )
    return filtered


def latest_series(df: pd.DataFrame) -> pd.DataFrame:
    """Return a single time series, sorted by reference date."""
    return (
        df.groupby("REF_DATE", as_index=False)["VALUE"]
        .mean()
        .sort_values("REF_DATE")
        .reset_index(drop=True)
    )


def statcan_gdp() -> pd.DataFrame:
    df = fetch_statcan_table(STATCAN_TABLES["gdp"]["url"])
    df = filter_dimension(df, ["GEO", "Geography"], "Canada")
    df = filter_dimension(
        df,
        ["North American Industry Classification System (NAICS)", "Industry"],
        "All industries",
    )
    # Use seasonally adjusted annual-rate chained-dollar GDP where available.
    df = filter_dimension(
        df,
        ["Seasonal adjustment"],
        "Seasonally adjusted at annual rates",
        required=False,
    )
    df = filter_dimension(
        df,
        ["Prices"],
        "Chained (2017) dollars",
        required=False,
    )
    series = latest_series(df)
    series["Growth (%)"] = series["VALUE"].pct_change() * 100
    series["YoY growth (%)"] = series["VALUE"].pct_change(12) * 100
    return series


def statcan_cpi() -> pd.DataFrame:
    df = fetch_statcan_table(STATCAN_TABLES["cpi"]["url"])
    df = filter_dimension(df, ["GEO", "Geography"], "Canada")
    df = filter_dimension(
        df,
        ["Products and product groups", "Products and product groups "],
        "All-items",
    )
    series = latest_series(df)
    series["Inflation (%)"] = series["VALUE"].pct_change(12) * 100
    return series


def statcan_employment() -> pd.DataFrame:
    df = fetch_statcan_table(STATCAN_TABLES["labour"]["url"])
    df = filter_dimension(df, ["GEO", "Geography"], "Canada")
    df = filter_dimension(df, ["Gender"], "Total - Gender")
    df = filter_dimension(df, ["Age group"], "15 years and over")
    df = filter_dimension(df, ["Statistics"], "Estimate")
    df = filter_dimension(
        df,
        ["Labour force characteristics"],
        "Employment",
    )
    df = filter_dimension(
        df,
        ["Data type"],
        "Seasonally adjusted",
        required=False,
    )
    series = latest_series(df)
    series["Monthly change (thousands)"] = series["VALUE"].diff()
    return series


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_boc_fx() -> pd.DataFrame:
    response = requests.get(BOC_URL, headers=HEADERS, timeout=30)
    response.raise_for_status()
    payload = response.json()
    observations = payload.get("observations", [])
    rows = []
    for item in observations:
        date_value = item.get("d")
        rate = item.get(BOC_SERIES, {}).get("v")
        if date_value and rate not in (None, ""):
            rows.append({"REF_DATE": pd.to_datetime(date_value), "VALUE": float(rate)})
    if not rows:
        raise ValueError("The Bank of Canada API returned no USD/CAD observations.")
    return pd.DataFrame(rows).sort_values("REF_DATE").reset_index(drop=True)


def format_date(value: pd.Timestamp) -> str:
    return pd.Timestamp(value).strftime("%b %Y")


def metric_delta(value: float, suffix: str = "") -> str:
    if pd.isna(value):
        return "N/A"
    sign = "+" if value > 0 else ""
    return f"{sign}{value:,.2f}{suffix}"


def load_indicator(label: str, loader):
    try:
        with st.spinner(f"Loading {label} from its official source..."):
            return loader(), None
    except Exception as exc:
        return None, str(exc)


# Header and controls
st.title("🇨🇦 Canada Economic Dashboard")
st.caption(
    "A live-updating view of Canada's latest published macroeconomic indicators. "
    "The dashboard retrieves the newest available observations from official sources."
)

with st.sidebar:
    st.header("Dashboard controls")
    if st.button("↻ Refresh data now", use_container_width=True):
        st.cache_data.clear()
        st.rerun()
    st.caption("Data is cached for up to 1 hour to reduce requests to public APIs.")
    st.divider()
    st.markdown("**Data frequency**")
    st.write("- GDP: Monthly")
    st.write("- CPI / inflation: Monthly")
    st.write("- Employment: Monthly")
    st.write("- USD/CAD: Daily")
    st.divider()
    st.caption(
        "Economic releases are not continuous real-time feeds. "
        "Each indicator displays its latest published reference period."
    )

# Load sources independently so one unavailable source does not break the page.
gdp, gdp_error = load_indicator("GDP", statcan_gdp)
cpi, cpi_error = load_indicator("inflation", statcan_cpi)
employment, employment_error = load_indicator("employment", statcan_employment)
fx, fx_error = load_indicator("USD/CAD", fetch_boc_fx)

errors = [
    ("GDP", gdp_error),
    ("Inflation", cpi_error),
    ("Employment", employment_error),
    ("USD/CAD", fx_error),
]
for name, error in errors:
    if error:
        st.warning(f"{name} data could not be loaded: {error}")

# Headline KPI row
cards = st.columns(4)

if gdp is not None and not gdp.empty:
    latest = gdp.iloc[-1]
    value = latest["VALUE"]
    delta = latest.get("Growth (%)", float("nan"))
    cards[0].metric(
        "GDP",
        f"${value / 1000:,.1f}B",
        metric_delta(delta, "% m/m"),
        help="Monthly GDP at basic prices, seasonally adjusted at annual rates, chained 2017 dollars. Values converted from millions to billions.",
    )
    cards[0].caption(f"Reference period: {format_date(latest['REF_DATE'])}")
else:
    cards[0].metric("GDP", "Unavailable")

if cpi is not None and not cpi.empty:
    latest = cpi.iloc[-1]
    inflation = latest.get("Inflation (%)", float("nan"))
    cards[1].metric(
        "CPI inflation",
        f"{inflation:.1f}%" if pd.notna(inflation) else "N/A",
        f"CPI index: {latest['VALUE']:.1f}",
        help="12-month percentage change in Canada's all-items Consumer Price Index.",
    )
    cards[1].caption(f"Reference period: {format_date(latest['REF_DATE'])}")
else:
    cards[1].metric("CPI inflation", "Unavailable")

if employment is not None and not employment.empty:
    latest = employment.iloc[-1]
    cards[2].metric(
        "Employment",
        f"{latest['VALUE']:,.1f}K",
        metric_delta(latest.get("Monthly change (thousands)", float("nan")), "K m/m"),
        help="Employment, persons 15 years and over, seasonally adjusted, in thousands.",
    )
    cards[2].caption(f"Reference period: {format_date(latest['REF_DATE'])}")
else:
    cards[2].metric("Employment", "Unavailable")

if fx is not None and not fx.empty:
    latest = fx.iloc[-1]
    prior = fx.iloc[-2]["VALUE"] if len(fx) > 1 else float("nan")
    cards[3].metric(
        "USD/CAD",
        f"C${latest['VALUE']:.4f}",
        metric_delta(latest["VALUE"] - prior, " CAD"),
        help="Canadian dollars per one US dollar. Bank of Canada daily exchange-rate series FXUSDCAD.",
    )
    cards[3].caption(f"Observation date: {latest['REF_DATE']:%d %b %Y}")
else:
    cards[3].metric("USD/CAD", "Unavailable")

st.divider()

# Historical charts
st.subheader("Economic indicators")

available = {
    "GDP": gdp,
    "Inflation": cpi,
    "Employment": employment,
    "USD/CAD": fx,
}
tabs = st.tabs(["GDP", "Inflation", "Employment", "USD/CAD"])

with tabs[0]:
    if gdp is not None and not gdp.empty:
        chart = gdp.copy()
        chart["GDP (C$ billions)"] = chart["VALUE"] / 1000
        fig = px.line(
            chart,
            x="REF_DATE",
            y="GDP (C$ billions)",
            title="Monthly GDP — all industries",
            labels={"REF_DATE": "Reference month"},
        )
        fig.update_layout(hovermode="x unified")
        st.plotly_chart(fig, use_container_width=True)
        latest = chart.iloc[-1]
        st.caption(
            f"Latest observation: {format_date(latest['REF_DATE'])}. "
            "GDP is shown in chained 2017 dollars, seasonally adjusted at annual rates."
        )
    else:
        st.info("GDP chart is unavailable because the source data could not be loaded.")

with tabs[1]:
    if cpi is not None and not cpi.empty:
        chart = cpi.dropna(subset=["Inflation (%)"])
        fig = px.line(
            chart,
            x="REF_DATE",
            y="Inflation (%)",
            title="All-items CPI — 12-month inflation rate",
            labels={"REF_DATE": "Reference month", "Inflation (%)": "Inflation (%)"},
        )
        fig.add_hline(y=2, line_dash="dash", annotation_text="2% reference")
        fig.update_layout(hovermode="x unified")
        st.plotly_chart(fig, use_container_width=True)
        st.caption(
            "Calculated from the year-over-year change in Statistics Canada's "
            "unadjusted all-items CPI index."
        )
    else:
        st.info("Inflation chart is unavailable because the source data could not be loaded.")

with tabs[2]:
    if employment is not None and not employment.empty:
        fig = px.line(
            employment,
            x="REF_DATE",
            y="VALUE",
            title="Employment — persons 15 years and over",
            labels={"REF_DATE": "Reference month", "VALUE": "Thousands of persons"},
        )
        fig.update_layout(hovermode="x unified")
        st.plotly_chart(fig, use_container_width=True)
        st.caption("Seasonally adjusted employment level, in thousands of persons.")
    else:
        st.info("Employment chart is unavailable because the source data could not be loaded.")

with tabs[3]:
    if fx is not None and not fx.empty:
        fig = px.line(
            fx,
            x="REF_DATE",
            y="VALUE",
            title="US dollar to Canadian dollar exchange rate",
            labels={"REF_DATE": "Observation date", "VALUE": "CAD per USD"},
        )
        fig.update_layout(hovermode="x unified")
        st.plotly_chart(fig, use_container_width=True)
        st.caption(
            "Bank of Canada daily series FXUSDCAD. A higher value means one US dollar "
            "buys more Canadian dollars."
        )
    else:
        st.info("USD/CAD chart is unavailable because the source data could not be loaded.")

# Latest observations table
st.divider()
st.subheader("Latest published observations")

summary_rows = []
if gdp is not None and not gdp.empty:
    row = gdp.iloc[-1]
    summary_rows.append({
        "Indicator": "GDP",
        "Latest value": f"C${row['VALUE'] / 1000:,.1f} billion",
        "Reference date": format_date(row["REF_DATE"]),
        "Change": metric_delta(row.get("Growth (%)", float("nan")), "% month over month"),
        "Source": "Statistics Canada",
    })
if cpi is not None and not cpi.empty:
    row = cpi.iloc[-1]
    summary_rows.append({
        "Indicator": "All-items CPI",
        "Latest value": f"{row['VALUE']:.1f} index points",
        "Reference date": format_date(row["REF_DATE"]),
        "Change": metric_delta(row.get("Inflation (%)", float("nan")), "% year over year"),
        "Source": "Statistics Canada",
    })
if employment is not None and not employment.empty:
    row = employment.iloc[-1]
    summary_rows.append({
        "Indicator": "Employment",
        "Latest value": f"{row['VALUE']:,.1f} thousand persons",
        "Reference date": format_date(row["REF_DATE"]),
        "Change": metric_delta(row.get("Monthly change (thousands)", float("nan")), " thousand m/m"),
        "Source": "Statistics Canada",
    })
if fx is not None and not fx.empty:
    row = fx.iloc[-1]
    summary_rows.append({
        "Indicator": "USD/CAD",
        "Latest value": f"{row['VALUE']:.4f} CAD per USD",
        "Reference date": f"{row['REF_DATE']:%d %b %Y}",
        "Change": "Daily observation",
        "Source": "Bank of Canada",
    })

if summary_rows:
    st.dataframe(pd.DataFrame(summary_rows), use_container_width=True, hide_index=True)
else:
    st.error("No indicators could be retrieved. Please try refreshing later.")

st.subheader("Sources and methodology")
source_col1, source_col2 = st.columns(2)
with source_col1:
    st.markdown(
        f"- [Statistics Canada — GDP, Table 36-10-0434-01]({STATCAN_TABLES['gdp']['source']})\n"
        f"- [Statistics Canada — CPI, Table 18-10-0004-01]({STATCAN_TABLES['cpi']['source']})\n"
        f"- [Statistics Canada — Labour force, Table 14-10-0287-01]({STATCAN_TABLES['labour']['source']})"
    )
with source_col2:
    st.markdown(
        f"- [Bank of Canada — Valet API documentation]({BOC_SOURCE})\n"
        f"- [Bank of Canada — Valet API guide](https://www.bankofcanada.ca/valet-api-how-to/)"
    )

st.caption(
    "GDP is reported in millions of chained 2017 dollars and displayed in billions. "
    "CPI inflation is calculated as the 12-month percentage change in the all-items CPI. "
    "Employment is seasonally adjusted and measured in thousands. USD/CAD is the "
    "Bank of Canada's daily CAD-per-USD rate. Statistics Canada and Bank of Canada "
    "data may be revised after initial publication."
)
st.caption(
    f"Dashboard page rendered: {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}. "
    "This is the refresh time, not the publication time of each economic series."
)
