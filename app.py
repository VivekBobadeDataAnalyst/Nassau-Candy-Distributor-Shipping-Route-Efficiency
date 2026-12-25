import glob
import os
import traceback
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Nassau Candy Route Efficiency", layout="wide")
st.title("Nassau Candy Distributor - Shipping Route Efficiency")

PRODUCT_TO_FACTORY = {
    "Wonka Bar - Nutty Crunch Surprise": "Lot's O' Nuts",
    "Wonka Bar - Fudge Mallows": "Lot's O' Nuts",
    "Wonka Bar -Scrumdiddlyumptious": "Lot's O' Nuts",
    "Wonka Bar - Scrumdiddlyumptious": "Lot's O' Nuts",
    "Wonka Bar - Milk Chocolate": "Wicked Choccy's",
    "Wonka Bar - Triple Dazzle Caramel": "Wicked Choccy's",
    "Laffy Taffy": "Sugar Shack",
    "SweeTARTS": "Sugar Shack",
    "Nerds": "Sugar Shack",
    "Fun Dip": "Sugar Shack",
    "Fizzy Lifting Drinks": "Sugar Shack",
    "Everlasting Gobstopper": "Secret Factory",
    "Hair Toffee": "The Other Factory",
    "Lickable Wallpaper": "Secret Factory",
    "Wonka Gum": "Secret Factory",
    "Kazookles": "The Other Factory",
}

def find_csv() -> str | None:
    for p in [
        "data/Nassau Candy Distributor.csv",
        "Nassau Candy Distributor.csv",
        *glob.glob("data/*.csv"),
        *glob.glob("*.csv"),
    ]:
        if os.path.isfile(p):
            return p
    return None

def load_csv_safe(source) -> pd.DataFrame:
    encodings = ("utf-8-sig", "cp1252", "latin-1")
    last_err = None
    for enc in encodings:
        for extra in ({"sep": ","}, {"sep": None, "engine": "python", "on_bad_lines": "skip"}):
            try:
                if hasattr(source, "seek"):
                    source.seek(0)
                df = pd.read_csv(source, encoding=enc, **extra)
                if df.shape[1] > 1 or extra.get("sep") is None:
                    return df
            except Exception as exc:
                last_err = exc
    raise RuntimeError(f"Failed to parse CSV: {last_err}")

try:
    uploaded = st.sidebar.file_uploader("Upload CSV (optional)", type=["csv"])
    csv_path = find_csv()

    if uploaded is not None:
        df = load_csv_safe(uploaded)
        st.caption("Source: Uploaded CSV")
    elif csv_path:
        df = load_csv_safe(csv_path)
        st.caption(f"Source: {csv_path}")
    else:
        st.warning("No CSV found in ./data or current folder. Upload a CSV in the sidebar.")
        st.stop()

    df.columns = [str(c).strip() for c in df.columns]

    order_col = next((c for c in df.columns if c.lower() == "order date"), None)
    ship_col = next((c for c in df.columns if c.lower() == "ship date"), None)
    if not order_col or not ship_col:
        st.error(f"Missing Order Date / Ship Date columns. Found: {list(df.columns)}")
        st.stop()

    df["Order Date"] = pd.to_datetime(df[order_col], errors="coerce")
    df["Ship Date"] = pd.to_datetime(df[ship_col], errors="coerce")
    df = df.dropna(subset=["Order Date", "Ship Date"]).copy()
    df["Lead Time (Days)"] = (df["Ship Date"] - df["Order Date"]).dt.days
    df = df[df["Lead Time (Days)"] >= 0].copy()

    if df.empty:
        st.warning("0 valid rows after date and lead-time validation.")
        st.stop()

    threshold = st.sidebar.slider("Delay threshold (days)", 1, 15, 5)
    df["Is_Delayed"] = df["Lead Time (Days)"] > threshold

    if "Product Name" in df.columns:
        df["Factory"] = df["Product Name"].astype(str).str.strip().map(PRODUCT_TO_FACTORY).fillna("Unmapped")
    else:
        df["Factory"] = "Unknown"

    state_col = next((c for c in df.columns if c.lower() in ("state/province", "state", "province")), None)
    if state_col:
        df["Route"] = df["Factory"] + " -> " + df[state_col].astype(str).str.strip()
    else:
        df["Route"] = df["Factory"]

    c1, c2, c3 = st.columns(3)
    c1.metric("Clean Shipments", f"{len(df):,}")
    c2.metric("Avg Lead Time", f"{df['Lead Time (Days)'].mean():.2f} d")
    c3.metric("Delay Rate", f"{df['Is_Delayed'].mean() * 100:.1f}%")

    route_summary = (
        df.groupby("Route", as_index=False)
        .agg(
            Shipments=("Lead Time (Days)", "count"),
            Avg_Lead_Time=("Lead Time (Days)", "mean"),
            Delay_Pct=("Is_Delayed", lambda s: round(float(s.mean() * 100), 1)),
        )
        .sort_values("Avg_Lead_Time", ascending=True)
    )
    route_summary["Avg_Lead_Time"] = route_summary["Avg_Lead_Time"].round(2)

    st.subheader("Top 10 Fastest Routes")
    st.plotly_chart(
        px.bar(route_summary.head(10), x="Avg_Lead_Time", y="Route", orientation="h"),
        use_container_width=True,
    )

    st.subheader("Route Leaderboard (Plain DataFrame)")
    st.dataframe(route_summary, use_container_width=True, hide_index=True)

except Exception as exc:
    st.error(f"App error: {exc}")
    with st.expander("Error Traceback"):
        st.code(traceback.format_exc())
