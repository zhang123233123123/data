from __future__ import annotations

import csv
import json
import math
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "official_data"
OUTPUT_DIR = ROOT / "demo_outputs"


LEGEND_WEIGHTS = {
    "Recycling Stations/Recycling Stores": 1.35,
    "Recycling Spots": 1.2,
    "Street Corner Recycling Shops": 1.15,
    "NGO Collection Points": 1.1,
    "Smart Bin": 1.05,
    "Recycling Bins at Public Place": 1.0,
    "Private Collection Points (e.g. housing estates, shopping centres)": 0.7,
}


def ensure_output_dir() -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)


def haversine_matrix(lat1: np.ndarray, lon1: np.ndarray, lat2: np.ndarray, lon2: np.ndarray) -> np.ndarray:
    """Return pairwise distances in km."""
    r = 6371.0
    lat1 = np.radians(lat1)[:, None]
    lon1 = np.radians(lon1)[:, None]
    lat2 = np.radians(lat2)[None, :]
    lon2 = np.radians(lon2)[None, :]
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
    c = 2 * np.arcsin(np.sqrt(a))
    return r * c


def minmax(series: pd.Series, invert: bool = False) -> pd.Series:
    numeric = pd.to_numeric(series, errors="coerce").fillna(0)
    lo = numeric.min()
    hi = numeric.max()
    if math.isclose(lo, hi):
        result = pd.Series(np.full(len(numeric), 50.0), index=numeric.index)
    else:
        result = (numeric - lo) / (hi - lo) * 100.0
    return 100.0 - result if invert else result


def parse_materials(value: str) -> list[str]:
    if not value:
        return []
    return sorted({part.strip() for part in value.split(",") if part.strip()})


def load_recycling_points() -> pd.DataFrame:
    df = pd.read_csv(DATA_DIR / "wasteless250918.csv")
    df["lat"] = pd.to_numeric(df["lat"], errors="coerce")
    df["lgt"] = pd.to_numeric(df["lgt"], errors="coerce")
    df = df.dropna(subset=["lat", "lgt"]).copy()
    df["materials"] = df["waste_type"].fillna("").map(parse_materials)
    df["material_count"] = df["materials"].map(len)
    df["legend_weight"] = df["legend"].map(LEGEND_WEIGHTS).fillna(0.9)
    df["station_weight"] = df["legend_weight"] * (1 + np.minimum(df["material_count"], 10) * 0.08)
    df["openhour_flag"] = df["openhour_en"].fillna("").str.strip().ne("").astype(int)
    return df


def load_estates() -> pd.DataFrame:
    with open(DATA_DIR / "BO_based_20260210_converted.geojson", encoding="utf-8") as handle:
        data = json.load(handle)
    rows = []
    for feature in data["features"]:
        props = feature.get("properties", {})
        geom = feature.get("geometry", {})
        coords = geom.get("coordinates", [None, None])
        rows.append(
            {
                "estate_name": props.get("NAME_OF_OCOMM_IN_ENG") or props.get("NAME_OF_OCOMM_IN_CHN") or "Unknown",
                "estate_address": props.get("ADDR_OF_BUILDING_IN_ENG") or props.get("ADDR_OF_BUILDING_IN_CHN") or "",
                "lon": coords[0],
                "lat": coords[1],
            }
        )
    df = pd.DataFrame(rows)
    df["lat"] = pd.to_numeric(df["lat"], errors="coerce")
    df["lon"] = pd.to_numeric(df["lon"], errors="coerce")
    return df.dropna(subset=["lat", "lon"]).copy()


def load_facilities() -> pd.DataFrame:
    with open(DATA_DIR / "EPDWMF_20260228.gdb_converted.geojson", encoding="utf-8") as handle:
        data = json.load(handle)
    rows = []
    for feature in data["features"]:
        props = feature.get("properties", {})
        geom = feature.get("geometry", {})
        coords = geom.get("coordinates", [None, None])
        rows.append(
            {
                "facility_name": props.get("NAME_EN") or props.get("NAME_TC") or "Unknown",
                "lon": coords[0],
                "lat": coords[1],
            }
        )
    df = pd.DataFrame(rows)
    df["lat"] = pd.to_numeric(df["lat"], errors="coerce")
    df["lon"] = pd.to_numeric(df["lon"], errors="coerce")
    return df.dropna(subset=["lat", "lon"]).copy()


def latest_public_rental_income() -> tuple[str, int, int]:
    path = DATA_DIR / "Table 130-06613A_en.csv"
    with open(path, newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.reader(handle))
    data_rows = [row for row in rows if len(row) >= 5 and row[0].strip().isdigit()]
    latest = max(data_rows, key=lambda row: row[0] + row[1])
    period = f"{latest[0]} {latest[1]}"
    return period, int(latest[2]), int(latest[4])


def assign_estate_districts(estates: pd.DataFrame, recycling: pd.DataFrame) -> pd.DataFrame:
    distances = haversine_matrix(
        estates["lat"].to_numpy(),
        estates["lon"].to_numpy(),
        recycling["lat"].to_numpy(),
        recycling["lgt"].to_numpy(),
    )
    nearest_idx = distances.argmin(axis=1)
    estates = estates.copy()
    estates["district_id"] = recycling.iloc[nearest_idx]["district_id"].to_numpy()
    return estates


def build_estate_metrics(estates: pd.DataFrame, recycling: pd.DataFrame, facilities: pd.DataFrame) -> pd.DataFrame:
    estate_to_station = haversine_matrix(
        estates["lat"].to_numpy(),
        estates["lon"].to_numpy(),
        recycling["lat"].to_numpy(),
        recycling["lgt"].to_numpy(),
    )
    estate_to_facility = haversine_matrix(
        estates["lat"].to_numpy(),
        estates["lon"].to_numpy(),
        facilities["lat"].to_numpy(),
        facilities["lon"].to_numpy(),
    )

    within_300 = estate_to_station <= 0.3
    within_500 = estate_to_station <= 0.5

    metrics: list[dict[str, object]] = []
    materials_series = recycling["materials"].tolist()

    for idx, estate in estates.iterrows():
        mask_300 = within_300[idx]
        mask_500 = within_500[idx]
        nearby_300 = recycling.loc[mask_300]
        nearby_500 = recycling.loc[mask_500]

        if not nearby_500.empty:
            nearby_distances = estate_to_station[idx][mask_500]
            distance_factor = np.clip(1 - (nearby_distances / 0.5), 0, 1)
            weighted_supply = float(np.sum(nearby_500["station_weight"].to_numpy() * distance_factor))
            material_set = sorted({item for mats in nearby_500["materials"] for item in mats})
            openhour_share = float(nearby_500["openhour_flag"].mean())
        else:
            weighted_supply = 0.0
            material_set = []
            openhour_share = 0.0

        nearest_facility_km = float(np.min(estate_to_facility[idx]))
        metrics.append(
            {
                "estate_name": estate["estate_name"],
                "estate_address": estate["estate_address"],
                "district_id": estate["district_id"],
                "lat": estate["lat"],
                "lon": estate["lon"],
                "nearby_points_300m": int(mask_300.sum()),
                "nearby_points_500m": int(mask_500.sum()),
                "nearby_material_categories_500m": len(material_set),
                "weighted_supply_500m": round(weighted_supply, 3),
                "nearby_openhour_share_500m": round(openhour_share, 3),
                "nearest_facility_km": round(nearest_facility_km, 3),
            }
        )
    return pd.DataFrame(metrics)


def build_district_metrics(estates: pd.DataFrame, recycling: pd.DataFrame, estate_metrics: pd.DataFrame) -> pd.DataFrame:
    district_recycling = recycling.groupby("district_id").size().rename("district_recycling_points")
    district_estates = estates.groupby("district_id").size().rename("district_estate_nodes")
    district_avg_supply = estate_metrics.groupby("district_id")["weighted_supply_500m"].mean().rename("avg_estate_supply_500m")
    district = pd.concat([district_recycling, district_estates, district_avg_supply], axis=1).fillna(0).reset_index()
    district["district_recycling_per_estate"] = district["district_recycling_points"] / district["district_estate_nodes"].replace(0, np.nan)
    district["district_recycling_per_estate"] = district["district_recycling_per_estate"].fillna(0)
    district["district_pressure_score"] = (
        minmax(district["district_recycling_per_estate"], invert=True) * 0.6
        + minmax(district["district_estate_nodes"]) * 0.4
    ).round(2)
    return district


def build_priority_scores(estate_metrics: pd.DataFrame, district_metrics: pd.DataFrame) -> pd.DataFrame:
    df = estate_metrics.merge(
        district_metrics[
            [
                "district_id",
                "district_recycling_points",
                "district_estate_nodes",
                "district_recycling_per_estate",
                "district_pressure_score",
            ]
        ],
        on="district_id",
        how="left",
    )
    local_gap_score = (
        minmax(df["weighted_supply_500m"], invert=True) * 0.5
        + minmax(df["nearby_points_300m"], invert=True) * 0.25
        + minmax(df["nearby_material_categories_500m"], invert=True) * 0.15
        + minmax(df["nearby_openhour_share_500m"], invert=True) * 0.10
    )
    feasibility_score = minmax(df["nearest_facility_km"], invert=True)
    df["local_gap_score"] = local_gap_score.round(2)
    df["feasibility_score"] = feasibility_score.round(2)
    df["priority_score"] = (
        df["local_gap_score"] * 0.65
        + df["district_pressure_score"] * 0.25
        + df["feasibility_score"] * 0.10
    ).round(2)
    return df.sort_values("priority_score", ascending=False).reset_index(drop=True)


def recommendation_tier(score: float) -> str:
    if score >= 75:
        return "Weekly mobile recycling support"
    if score >= 65:
        return "Bi-weekly mobile recycling support"
    if score >= 55:
        return "Pilot mobile recycling pop-up"
    return "Monitor existing fixed-network performance"


def build_reason(row: pd.Series, thresholds: dict[str, float]) -> str:
    reasons = []
    if row["nearby_points_300m"] <= thresholds["nearby_points_300m"]:
        reasons.append("limited immediate recycling access")
    if row["nearby_material_categories_500m"] <= thresholds["nearby_material_categories_500m"]:
        reasons.append("limited material variety nearby")
    if row["district_pressure_score"] >= thresholds["district_pressure_score"]:
        reasons.append("high residential pressure within district")
    if row["nearest_facility_km"] <= thresholds["nearest_facility_km"]:
        reasons.append("logistically close to waste facility support")
    return "; ".join(reasons[:3]) or "moderate gap with feasible mobile support"


def add_recommendations(df: pd.DataFrame) -> pd.DataFrame:
    thresholds = {
        "nearby_points_300m": float(df["nearby_points_300m"].quantile(0.25)),
        "nearby_material_categories_500m": float(df["nearby_material_categories_500m"].quantile(0.25)),
        "district_pressure_score": float(df["district_pressure_score"].quantile(0.75)),
        "nearest_facility_km": float(df["nearest_facility_km"].median()),
    }
    df = df.copy()
    df["recommended_action"] = df["priority_score"].map(recommendation_tier)
    df["reason_summary"] = df.apply(build_reason, axis=1, thresholds=thresholds)
    return df


def save_csv_outputs(priority_df: pd.DataFrame, district_df: pd.DataFrame) -> None:
    priority_cols = [
        "estate_name",
        "district_id",
        "lat",
        "lon",
        "nearby_points_300m",
        "nearby_points_500m",
        "nearby_material_categories_500m",
        "weighted_supply_500m",
        "district_recycling_points",
        "district_estate_nodes",
        "district_recycling_per_estate",
        "local_gap_score",
        "district_pressure_score",
        "feasibility_score",
        "priority_score",
        "recommended_action",
        "reason_summary",
    ]
    priority_df.to_csv(OUTPUT_DIR / "estate_priority_ranking.csv", index=False, columns=priority_cols)
    district_df.sort_values("district_pressure_score", ascending=False).to_csv(
        OUTPUT_DIR / "district_gap_summary.csv",
        index=False,
    )
    priority_df.head(10).to_csv(OUTPUT_DIR / "top_10_mobile_support_estates.csv", index=False, columns=priority_cols)


def export_frontend_data(priority_df: pd.DataFrame, district_df: pd.DataFrame, recycling: pd.DataFrame) -> None:
    frontend_dir = ROOT / "frontend" / "public" / "data"
    frontend_dir.mkdir(parents=True, exist_ok=True)

    period, public_income, private_income = latest_public_rental_income()
    high_priority_count = int((priority_df["priority_score"] >= 75).sum())
    zero_access_count = int((priority_df["nearby_points_300m"] == 0).sum())

    recycling_points = recycling[["lat", "lgt", "district_id", "legend"]].rename(columns={"lgt": "lon"}).copy()
    recycling_points["lat"] = recycling_points["lat"].round(6)
    recycling_points["lon"] = recycling_points["lon"].round(6)

    estate_cols = [
        "estate_name",
        "district_id",
        "lat",
        "lon",
        "priority_score",
        "recommended_action",
        "reason_summary",
        "nearby_points_300m",
        "nearby_points_500m",
        "nearby_material_categories_500m",
        "district_pressure_score",
        "weighted_supply_500m",
    ]
    estates = priority_df[estate_cols].copy()
    estates["lat"] = estates["lat"].round(6)
    estates["lon"] = estates["lon"].round(6)
    estates["priority_score"] = estates["priority_score"].round(2)
    estates["weighted_supply_500m"] = estates["weighted_supply_500m"].round(2)

    districts = district_df.sort_values("district_pressure_score", ascending=False).copy()
    districts["district_pressure_score"] = districts["district_pressure_score"].round(2)
    districts["district_recycling_per_estate"] = districts["district_recycling_per_estate"].round(2)
    districts["avg_estate_supply_500m"] = districts["avg_estate_supply_500m"].round(2)

    payload = {
        "meta": {
            "title": "Recycling Service Gaps in Hong Kong",
            "subtitle": "基于官方数据的回收服务缺口识别与流动补位建议",
            "period": period,
        },
        "stats": {
            "recyclingPoints": int(len(recycling_points)),
            "estateNodes": int(len(estates)),
            "highPriorityEstates": high_priority_count,
            "zeroAccessEstates": zero_access_count,
            "topCandidateCount": 10,
        },
        "equityContext": {
            "publicRentalIncome": public_income,
            "privatePermanentIncome": private_income,
        },
        "topCandidates": estates.head(10).to_dict(orient="records"),
        "estates": estates.to_dict(orient="records"),
        "districts": districts.to_dict(orient="records"),
        "recyclingPoints": recycling_points.to_dict(orient="records"),
    }
    with open(frontend_dir / "frontend_data.json", "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False)


def plot_priority_map(priority_df: pd.DataFrame, recycling: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(10, 8))
    ax.scatter(recycling["lgt"], recycling["lat"], s=4, c="#c7c7c7", alpha=0.35, label="Existing recycling points")
    estate_scatter = ax.scatter(
        priority_df["lon"],
        priority_df["lat"],
        c=priority_df["priority_score"],
        cmap="YlOrRd",
        s=26,
        alpha=0.85,
        edgecolor="none",
        label="Residential estate nodes",
    )
    top10 = priority_df.head(10)
    ax.scatter(top10["lon"], top10["lat"], s=80, facecolors="none", edgecolors="#8b0000", linewidths=1.3, label="Top 10 mobile support candidates")
    fig.colorbar(estate_scatter, ax=ax, label="Priority score")
    ax.set_title("Recycling service gap map and mobile support priorities")
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "priority_gap_map.png", dpi=220)
    plt.close(fig)


def plot_priority_bar(priority_df: pd.DataFrame) -> None:
    top15 = priority_df.head(15).iloc[::-1]
    fig, ax = plt.subplots(figsize=(10, 8))
    ax.barh(top15["estate_name"], top15["priority_score"], color="#cc5500")
    ax.set_title("Top 15 estates for mobile recycling support")
    ax.set_xlabel("Priority score")
    ax.set_ylabel("Estate")
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "top15_priority_bar.png", dpi=220)
    plt.close(fig)


def plot_district_quadrant(district_df: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(10, 8))
    x = district_df["district_recycling_per_estate"]
    y = district_df["district_estate_nodes"]
    ax.scatter(x, y, s=90, c=district_df["district_pressure_score"], cmap="OrRd", edgecolor="#333333", linewidth=0.5)
    ax.axvline(x.median(), color="#666666", linestyle="--", linewidth=1)
    ax.axhline(y.median(), color="#666666", linestyle="--", linewidth=1)
    for _, row in district_df.iterrows():
        if row["district_pressure_score"] >= district_df["district_pressure_score"].quantile(0.75):
            ax.annotate(row["district_id"], (row["district_recycling_per_estate"], row["district_estate_nodes"]), fontsize=8, xytext=(4, 4), textcoords="offset points")
    ax.set_title("District pressure quadrant: estates vs recycling supply")
    ax.set_xlabel("Recycling points per estate node")
    ax.set_ylabel("Residential estate nodes")
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "district_pressure_quadrant.png", dpi=220)
    plt.close(fig)


def markdown_table(df: pd.DataFrame) -> str:
    headers = list(df.columns)
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for _, row in df.iterrows():
        lines.append("| " + " | ".join(str(row[col]) for col in headers) + " |")
    return "\n".join(lines)


def write_brief(priority_df: pd.DataFrame, district_df: pd.DataFrame, recycling: pd.DataFrame, estates: pd.DataFrame, facilities: pd.DataFrame) -> None:
    period, public_income, private_income = latest_public_rental_income()
    top10 = priority_df.head(10)[["estate_name", "district_id", "priority_score", "recommended_action", "reason_summary"]].copy()
    top10["priority_score"] = top10["priority_score"].map(lambda v: f"{v:.2f}")
    top_districts = district_df.sort_values("district_pressure_score", ascending=False).head(5)[
        ["district_id", "district_pressure_score", "district_recycling_points", "district_estate_nodes", "district_recycling_per_estate"]
    ].copy()
    top_districts["district_pressure_score"] = top_districts["district_pressure_score"].map(lambda v: f"{v:.2f}")
    top_districts["district_recycling_per_estate"] = top_districts["district_recycling_per_estate"].map(lambda v: f"{v:.2f}")

    text = f"""# Demo Brief: Recycling Gap Diagnosis and Mobile Support

## What this analysis covers

- Existing recycling network: {len(recycling):,} points
- Residential estate nodes used as gap anchors: {len(estates):,}
- Waste management facilities used as feasibility anchors: {len(facilities):,}
- Geographic unit for supply pressure context: district

## Headline readout

This prototype is strong enough to support a competition demo that identifies where recycling service gaps are most likely to exist and where mobile recycling vehicles can be deployed first. It should be presented as a prioritization and intervention framework, not as a real-time optimization engine.

The top-ranked locations are driven by three signals:

1. weak nearby recycling supply within 300m to 500m
2. limited material variety or service richness around the estate
3. district-level housing pressure relative to available recycling points

## Equity context

The latest housing income table in the workspace shows that in {period}, median monthly household income was HK${public_income:,} for public rental housing versus HK${private_income:,} for private permanent housing. This supports an equity-first framing for the wider policy story, although this statistic is contextual and is not directly part of the estate ranking formula.

## Top 5 pressure districts

{markdown_table(top_districts)}

## Top 10 mobile support candidates

{markdown_table(top10)}

## Demo-safe claims

- We can show where service gaps are more likely.
- We can rank estates or clusters for mobile recycling support.
- We can explain why these locations rise to the top.
- We should not claim route optimality, real-time demand prediction, or confirmed downstream recycling outcomes.

## Key assumptions

- Estate districts are inferred from the nearest existing recycling point.
- Local service adequacy is approximated using nearby station count, weighted station richness, and material variety.
- Mobile recycling support is framed as a flexible supplement to the fixed network.
"""
    (OUTPUT_DIR / "demo_brief.md").write_text(text, encoding="utf-8")


def main() -> None:
    ensure_output_dir()
    recycling = load_recycling_points()
    estates = assign_estate_districts(load_estates(), recycling)
    facilities = load_facilities()
    estate_metrics = build_estate_metrics(estates, recycling, facilities)
    district_metrics = build_district_metrics(estates, recycling, estate_metrics)
    priority_df = add_recommendations(build_priority_scores(estate_metrics, district_metrics))
    save_csv_outputs(priority_df, district_metrics)
    export_frontend_data(priority_df, district_metrics, recycling)
    plot_priority_map(priority_df, recycling)
    plot_priority_bar(priority_df)
    plot_district_quadrant(district_metrics)
    write_brief(priority_df, district_metrics, recycling, estates, facilities)
    print(f"Wrote demo assets to {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
