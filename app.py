"""
Canada Economic Dashboard
=========================
A Streamlit dashboard showing the latest published data for:
  * Real GDP (Statistics Canada)
  * Consumer price inflation (Statistics Canada)
  * Employment / unemployment (Statistics Canada, Labour Force Survey)
  * USD/CAD exchange rate (Bank of Canada)

Data sources (primary only):
  * Statistics Canada Web Data Service (WDS): https://www150.statcan.gc.ca/n1/en/type/data
  * Bank of Canada Valet API:                 https://www.bankofcanada.ca/valet/docs
"""

import datetime as dt

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #
st.set_page_config(
    page_title="Canada Economic Dashboard",
    page_icon="🇨🇦",
    layout="wide",
)

STATCAN_WDS = "https://www150.statcan.gc.ca/t1/wds/rest"
BOC_VALET = "https://www.bankofcanada.ca/valet"

# Statistics Canada vector IDs. The sidebar shows the official series title
# returned by StatCan for each one so you can verify / swap them easily.
VECTORS = {
    # Table 36-10-0104-01: GDP at market prices, expenditure-based,
    # chained (2017) dollars, seasonally adjusted at annual rates (quarterly)
    "gdp_quarterly": 62305752,
    # Table 36-10-0434-01: GDP at basic prices, all industries,
    # chained (2017) dollars, seasonally adjusted (monthly)
    "gdp_monthly": 65201210,
    # Table 18-10-0004-01: Consumer Price Index, all-items, Canada (2002=100)
    "cpi": 41690973,
    # Table 14-10-0287-01: Labour Force Survey, Canada, seasonally adjusted
    "unemployment_rate": 2062815,
    "employment": 2062811,
}

BOC_INFLATION_TARGET = 2.0  # Bank of Canada 2% inflation-control target

HTTP_TIMEOUT = 30
HEADERS = {"User-Agent": "canada-economic-dashboard/1.0 (Streamlit)"}


# --------------------------------------------------------------------------- #
# Data access
# --------------------------------------------------------------------------- #
@st.cache_data(ttl=60 * 60, show_spinner=False)
def fetch_statcan_series(vector_id: int, latest_n: int) -> pd.DataFrame:
    """Latest N observations for a StatCan vector, in absolute units."""
    resp = requests.post(
        f"{STATCAN_WDS}/getDataFromVectorsAndLatestNPeriods",
        json=[{"vectorId": vector_id, "latestN": latest_n}],
        headers=HEADERS,
        timeout=HTTP_TIMEOUT,
    )
    resp.raise_for_status()
    payload = resp.json()[0]
    if payload.get("status") != "SUCCESS":
        raise RuntimeError(f"StatCan returned status {payload.get('status')} for v{vector_id}")

    points = payload["object"]["vectorDataPoint"]
    df = pd.DataFrame(points)
    df["date"] = pd.to_datetime(df["refPer"])
    # scalarFactorCode: 0=units, 3=thousands, 6=millions, 9=billions (power of 10)
    df["value"] = pd.to_numeric(df["value"], errors="coerce") * (10 ** df["scalarFactorCode"].astype(int))
    df["release"] = pd.to_datetime(df["releaseTime"], errors="coerce")
    df = df[["date", "value", "release"]].dropna(subset=["value"])
    return df.sort_values("date").reset_index(drop=True)


@st.cache_data(ttl=24 * 60 * 60, show_spinner=False)
def fetch_statcan_title(vector_id: int) -> str:
    """Official series title for a vector (used for transparency in the sidebar)."""
    try:
        resp = requests.post(
            f"{STATCAN_WDS}/getSeriesInfoFromVector",
            json=[{"vectorId": vector_id}],
            headers=HEADERS,
            timeout=HTTP_TIMEOUT,
        )
        resp.raise_for_status()
        obj = resp.json()[0]["object"]
        return f"Table {obj.get('productId')} – {obj.get('SeriesTitleEn')}"
    except Exception:
        return "Title unavailable"


@st.cache_data(ttl=15 * 60, show_spinner=False)
def fetch_usdcad(years: int = 10) -> pd.DataFrame:
    """Daily USD/CAD (Canadian dollars per 1 US dollar) from the Bank of Canada."""
    start = (dt.date.today() - dt.timedelta(days=365 * years)).isoformat()
    resp = requests.get(
        f"{BOC_VALET}/observations/FXUSDCAD/json",
        params={"start_date": start},
        headers=HEADERS,
        timeout=HTTP_TIMEOUT,
    )
    resp.raise_for_status()
    obs = resp.json()["observations"]
    df = pd.DataFrame(
        {
            "date": pd.to_datetime([o["d"] for o in obs]),
            "rate": [float(o["FXUSDCAD"]["v"]) for o in obs],
        }
    )
    return df.sort_values("date").reset_index(drop=True)


def safe_load(label: str, func, *args):
    """Run a loader; show a friendly warning (not a crash) on failure."""
    try:
        return func(*args)
    except Exception as exc:  # noqa: BLE001
        st.warning(f"Could not load {label}: {exc}")
        return None


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def quarter_label(ts: pd.Timestamp) -> str:
    return f"Q{(ts.month - 1) // 3 + 1} {ts.year}"


def release_caption(df: pd.DataFrame) -> str:
    rel = df["release"].dropna()
    return f"Released {rel.iloc[-1]:%b %d, %Y}" if not rel.empty else ""


def trim_years(df: pd.DataFrame, years: int, col: str = "date") -> pd.DataFrame:
    cutoff = df[col].max() - pd.DateOffset(years=years)
    return df[df[col] >= cutoff]


def base_layout(fig: go.Figure, title: str, y_title: str) -> go.Figure:
    fig.update_layout(
        title=title,
        yaxis_title=y_title,
        margin=dict(l=10, r=10, t=50, b=10),
        height=380,
        hovermode="x unified",
        showlegend=False,
    )
    return fig


def line_chart(df, x, y, title, y_title, hline=None, hline_label=None):
    fig = go.Figure(go.Scatter(x=df[x], y=df[y], mode="lines", line=dict(width=2.5)))
    if hline is not None:
        fig.add_hline(y=hline, line_dash="dash", annotation_text=hline_label, annotation_position="top left")
    return base_layout(fig, title, y_title)


def bar_chart(df, x, y, title, y_title):
    colors = ["#2e8b57" if v >= 0 else "#c0392b" for v in df[y]]
    fig = go.Figure(go.Bar(x=df[x], y=df[y], marker_color=colors))
    return base_layout(fig, title, y_title)


# --------------------------------------------------------------------------- #
# Sidebar
# --------------------------------------------------------------------------- #
with st.sidebar:
    st.header("Settings")
    years = st.select_slider("Chart history (years)", options=[1, 2, 3, 5, 10], value=5)
    if st.button("🔄 Refresh data"):
        st.cache_data.clear()
        st.rerun()

    st.divider()
    st.subheader("Data sources")
    st.markdown(
        "- [Statistics Canada](https://www150.statcan.gc.ca/n1/en/type/data) – GDP, CPI, Labour Force Survey\n"
        "- [Bank of Canada Valet API](https://www.bankofcanada.ca/valet/docs) – USD/CAD"
    )
    with st.expander("Series used (verified live from StatCan)"):
        for name, vid in VECTORS.items():
            st.caption(f"**v{vid}** ({name})")
            st.caption(fetch_statcan_title(vid))

# --------------------------------------------------------------------------- #
# Load data
# --------------------------------------------------------------------------- #
st.title("🇨🇦 Canada Economic Dashboard")
st.caption(
    "Latest official releases from Statistics Canada and the Bank of Canada. "
    "Figures update automatically when new data are published (cached for up to 1 hour; FX up to 15 minutes)."
)

gdp_q = safe_load("quarterly GDP", fetch_statcan_series, VECTORS["gdp_quarterly"], 60)
gdp_m = safe_load("monthly GDP", fetch_statcan_series, VECTORS["gdp_monthly"], 60)
cpi = safe_load("CPI", fetch_statcan_series, VECTORS["cpi"], 180)
unemp = safe_load("unemployment rate", fetch_statcan_series, VECTORS["unemployment_rate"], 180)
emp = safe_load("employment", fetch_statcan_series, VECTORS["employment"], 180)
fx = safe_load("USD/CAD", fetch_usdcad, 10)

# Derived series
if gdp_q is not None and len(gdp_q) > 4:
    gdp_q["qoq_annualized"] = ((gdp_q["value"] / gdp_q["value"].shift(1)) ** 4 - 1) * 100
    gdp_q["yoy"] = gdp_q["value"].pct_change(4) * 100
if gdp_m is not None and len(gdp_m) > 1:
    gdp_m["mom"] = gdp_m["value"].pct_change(1) * 100
if cpi is not None and len(cpi) > 12:
    cpi["yoy"] = cpi["value"].pct_change(12) * 100
if unemp is not None:
    unemp["rate"] = unemp["value"]  # StatCan returns the rate in percent
if emp is not None and len(emp) > 1:
    emp["change_k"] = emp["value"].diff() / 1_000  # persons -> thousands

# --------------------------------------------------------------------------- #
# Headline metrics
# --------------------------------------------------------------------------- #
c1, c2, c3, c4 = st.columns(4)

with c1:
    if gdp_q is not None and "qoq_annualized" in gdp_q and gdp_q["qoq_annualized"].notna().any():
        last = gdp_q.dropna(subset=["qoq_annualized", "yoy"]).iloc[-1]
        st.metric(
            f"Real GDP growth, {quarter_label(last['date'])}",
            f"{last['qoq_annualized']:.1f}%",
            f"{last['yoy']:+.1f}% y/y",
        )
        st.caption(f"Quarterly, annualized rate · {release_caption(gdp_q)}")
        if gdp_m is not None and "mom" in gdp_m and gdp_m["mom"].notna().any():
            m = gdp_m.dropna(subset=["mom"]).iloc[-1]
            st.caption(f"Monthly GDP ({m['date']:%b %Y}): {m['mom']:+.2f}% m/m")

with c2:
    if cpi is not None and "yoy" in cpi and cpi["yoy"].notna().any():
        valid = cpi.dropna(subset=["yoy"])
        last = valid.iloc[-1]
        delta = last["yoy"] - valid.iloc[-2]["yoy"] if len(valid) > 1 else None
        st.metric(
            f"CPI inflation, {last['date']:%b %Y}",
            f"{last['yoy']:.1f}% y/y",
            f"{delta:+.1f} pp vs prior month" if delta is not None else None,
            delta_color="inverse",
        )
        st.caption(f"All-items, Canada · {release_caption(cpi)}")

with c3:
    if unemp is not None and not unemp.empty:
        last = unemp.iloc[-1]
        delta = last["rate"] - unemp.iloc[-2]["rate"] if len(unemp) > 1 else None
        st.metric(
            f"Unemployment rate, {last['date']:%b %Y}",
            f"{last['rate']:.1f}%",
            f"{delta:+.1f} pp vs prior month" if delta is not None else None,
            delta_color="inverse",
        )
        if emp is not None and "change_k" in emp and emp["change_k"].notna().any():
            e = emp.dropna(subset=["change_k"]).iloc[-1]
            st.caption(f"Employment {e['change_k']:+,.1f}k m/m · {release_caption(unemp)}")
        else:
            st.caption(release_caption(unemp))

with c4:
    if fx is not None and len(fx) > 1:
        last, prev = fx.iloc[-1], fx.iloc[-2]
        st.metric(
            f"USD/CAD, {last['date']:%b %d, %Y}",
            f"{last['rate']:.4f}",
            f"{(last['rate'] / prev['rate'] - 1) * 100:+.2f}% d/d",
            delta_color="off",
        )
        st.caption("C$ per US$1 · Bank of Canada daily rate")

st.divider()

# --------------------------------------------------------------------------- #
# Detail tabs
# --------------------------------------------------------------------------- #
tab_gdp, tab_cpi, tab_labour, tab_fx = st.tabs(["GDP", "Inflation", "Labour market", "USD/CAD"])

with tab_gdp:
    if gdp_q is not None and "qoq_annualized" in gdp_q:
        d = trim_years(gdp_q.dropna(subset=["qoq_annualized"]), years)
        d = d.assign(label=d["date"].map(quarter_label))
        fig = bar_chart(d, "label", "qoq_annualized", "Real GDP growth, quarter-over-quarter (annualized %)", "%")
        st.plotly_chart(fig, use_container_width=True)
        fig2 = line_chart(d, "label", "yoy", "Real GDP growth, year-over-year (%)", "%", hline=0)
        st.plotly_chart(fig2, use_container_width=True)
        with st.expander("Data table"):
            st.dataframe(d[["label", "value", "qoq_annualized", "yoy", "release"]].iloc[::-1], use_container_width=True)
    if gdp_m is not None and "mom" in gdp_m:
        d = trim_years(gdp_m.dropna(subset=["mom"]), min(years, 3))
        st.plotly_chart(
            bar_chart(d, "date", "mom", "Monthly real GDP (industry basis), month-over-month (%)", "%"),
            use_container_width=True,
        )

with tab_cpi:
    if cpi is not None and "yoy" in cpi:
        d = trim_years(cpi.dropna(subset=["yoy"]), years)
        fig = line_chart(
            d, "date", "yoy", "CPI all-items inflation, year-over-year (%)", "%",
            hline=BOC_INFLATION_TARGET, hline_label="Bank of Canada 2% target",
        )
        st.plotly_chart(fig, use_container_width=True)
        with st.expander("Data table"):
            st.dataframe(d[["date", "value", "yoy", "release"]].iloc[::-1], use_container_width=True)

with tab_labour:
    if unemp is not None:
        d = trim_years(unemp, years)
        st.plotly_chart(
            line_chart(d, "date", "rate", "Unemployment rate, seasonally adjusted (%)", "%"),
            use_container_width=True,
        )
    if emp is not None and "change_k" in emp:
        d = trim_years(emp.dropna(subset=["change_k"]), years)
        st.plotly_chart(
            bar_chart(d, "date", "change_k", "Monthly change in employment (thousands)", "thousands"),
            use_container_width=True,
        )
        with st.expander("Data table"):
            st.dataframe(d[["date", "value", "change_k", "release"]].iloc[::-1], use_container_width=True)

with tab_fx:
    if fx is not None:
        span = st.radio("Range", ["1M", "3M", "6M", "1Y", "5Y", "10Y"], index=3, horizontal=True)
        days = {"1M": 30, "3M": 91, "6M": 182, "1Y": 365, "5Y": 365 * 5, "10Y": 365 * 10}[span]
        d = fx[fx["date"] >= fx["date"].max() - pd.Timedelta(days=days)]
        st.plotly_chart(
            line_chart(d, "date", "rate", "USD/CAD (C$ per US$1)", "CAD per USD"),
            use_container_width=True,
        )
        with st.expander("Data table"):
            st.dataframe(d.iloc[::-1], use_container_width=True)

st.divider()
st.caption(
    "Sources: Statistics Canada (Tables 36-10-0104-01, 36-10-0434-01, 18-10-0004-01, 14-10-0287-01) "
    "and Bank of Canada Valet API (FXUSDCAD). Macro indicators are published on a schedule "
    "(monthly or quarterly), so 'real time' means the latest official release; the Bank of Canada "
    "exchange rate is a daily rate published once per business day."
)
