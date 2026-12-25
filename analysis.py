import os
import sys
import glob
import pandas as pd

OUTPUT_DIR = "outputs"
DELAY_THRESHOLD = 5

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

def find_csv() -> str:
    candidates = [
        "data/Nassau Candy Distributor.csv",
        "Nassau Candy Distributor.csv",
        *glob.glob("data/*.csv"),
        *glob.glob("*.csv"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return ""

def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    csv_path = find_csv()
    if not csv_path:
        print("ERROR: No CSV found in . or ./data")
        print("Files in current dir:", os.listdir("."))
        sys.exit(1)

    print(f"Using CSV: {csv_path}")
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            df = pd.read_csv(csv_path, encoding=enc)
            print(f"Loaded with encoding: {enc}")
            break
        except UnicodeDecodeError:
            continue
    df.columns = [c.strip() for c in df.columns]
    print(f"Raw rows: {len(df):,}")

    rename_map = {}
    for col in df.columns:
        low = col.lower()
        if low in ("state", "state/province", "province"):
            rename_map[col] = "State/Province"
        elif low == "country":
            rename_map[col] = "Country/Region"
    if rename_map:
        df = df.rename(columns=rename_map)

    od = pd.to_datetime(df["Order Date"], errors="coerce")
    sd = pd.to_datetime(df["Ship Date"], errors="coerce")
    if od.isna().mean() > 0.5:
        od = pd.to_datetime(df["Order Date"], errors="coerce", dayfirst=True)
        sd = pd.to_datetime(df["Ship Date"], errors="coerce", dayfirst=True)

    df["Order Date"] = od
    df["Ship Date"] = sd
    df = df.dropna(subset=["Order Date", "Ship Date", "Product Name", "State/Province", "Region"]).copy()

    for col in ["Ship Mode", "City", "State/Province", "Region", "Division", "Product Name"]:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()

    df["Lead Time (Days)"] = (df["Ship Date"] - df["Order Date"]).dt.days
    df = df[df["Lead Time (Days)"] >= 0].copy()
    print(f"Clean rows: {len(df):,}")

    if df.empty:
        print("ERROR: 0 rows remaining after cleaning.")
        sys.exit(1)

    df["Factory"] = df["Product Name"].map(PRODUCT_TO_FACTORY).fillna("Unmapped Factory")
    df["Route_State"] = df["Factory"] + " -> " + df["State/Province"]
    df["Is_Delayed"] = (df["Lead Time (Days)"] > DELAY_THRESHOLD).astype(int)

    route_state = df.groupby("Route_State", as_index=False).agg(
        Total_Shipments=("Order ID", "count"),
        Avg_Lead_Time=("Lead Time (Days)", "mean"),
        Lead_Time_Std=("Lead Time (Days)", "std"),
        Delay_Rate_Pct=("Is_Delayed", lambda s: s.mean() * 100),
        Total_Sales=("Sales", "sum") if "Sales" in df.columns else ("Order ID", "count"),
        Total_Profit=("Gross Profit", "sum") if "Gross Profit" in df.columns else ("Order ID", "count"),
    )
    route_state["Lead_Time_Std"] = route_state["Lead_Time_Std"].fillna(0)
    route_state = route_state.sort_values("Avg_Lead_Time", ascending=True)

    route_state.to_csv(f"{OUTPUT_DIR}/route_state_efficiency.csv", index=False)
    route_state.head(10).to_csv(f"{OUTPUT_DIR}/top_10_routes.csv", index=False)
    route_state.tail(10).to_csv(f"{OUTPUT_DIR}/bottom_10_routes.csv", index=False)

    print(f"Unmapped products: {(df['Factory'] == 'Unmapped Factory').sum():,}")
    print(f"Avg Lead Time: {df['Lead Time (Days)'].mean():.2f} days")
    print(f"Delay Rate (>{DELAY_THRESHOLD}d): {df['Is_Delayed'].mean() * 100:.2f}%")
    print(f"Saved CSVs to: {os.path.abspath(OUTPUT_DIR)}")

if __name__ == "__main__":
    main()
