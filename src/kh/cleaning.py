"""Filtering, deduplication and the listing census. Operates on pandas DataFrames.

Expected columns (as produced by the portal parsers later):
  transaction_type, property_type, price_kes, floor_area_sqm, location_id,
  bedrooms, bathrooms, scraped_at
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def apply_filters(df: pd.DataFrame, cfg: dict) -> tuple[pd.DataFrame, dict]:
    """Sale-only, allowed types, junk-price and junk-area filters.
    Returns (clean_df, drop_report). Missing floor area is kept (XGBoost handles NaN)."""
    c = cfg["cleaning"]
    report: dict[str, int] = {"input_rows": len(df)}
    out = df.copy()

    def drop(mask_keep: pd.Series, reason: str):
        nonlocal out
        report[reason] = int((~mask_keep).sum())
        out = out[mask_keep]

    drop(out["transaction_type"] == "sale", "dropped_not_sale")
    drop(out["property_type"].isin(c["allowed_property_types"]), "dropped_bad_property_type")
    drop(
        out["price_kes"].between(c["price_kes_min"], c["price_kes_max"]),
        "dropped_price_out_of_range",
    )
    area_ok = out["floor_area_sqm"].isna() | out["floor_area_sqm"].between(
        c["floor_area_sqm_min"], c["floor_area_sqm_max"]
    )
    drop(area_ok, "dropped_area_out_of_range")
    report["output_rows"] = len(out)
    return out.reset_index(drop=True), report


def dedupe(df: pd.DataFrame, price_tolerance: float = 0.03) -> pd.DataFrame:
    """Near-duplicate detection.

    Block on (location_id, property_type, bedrooms, bathrooms, rounded floor area).
    Within a block, listings whose prices fall within `price_tolerance` of the
    cluster's first (lowest) price share a `dup_group_id`. The first row of each
    group is kept (is_duplicate=False); the rest are flagged.

    Known trade-off: identical units in one development (same size, same price)
    collapse into one group. That is usually the right call for a price model,
    but check it during the hand audit.

    Use `dup_group_id` as the group key in GroupKFold so near-duplicates never
    straddle train and test.
    """
    out = df.copy().reset_index(drop=True)
    sentinel = -1
    block_cols = pd.DataFrame(
        {
            "loc": out["location_id"].fillna(sentinel),
            "ptype": out["property_type"].fillna("?"),
            "beds": out["bedrooms"].fillna(sentinel),
            "baths": out["bathrooms"].fillna(sentinel),
            "area": out["floor_area_sqm"].round().fillna(sentinel),
        }
    )
    out["_block"] = block_cols.astype(str).agg("|".join, axis=1)

    group_ids = np.zeros(len(out), dtype="int64")
    is_dup = np.zeros(len(out), dtype=bool)
    next_group = 1

    sort_cols = ["price_kes"] + (["scraped_at"] if "scraped_at" in out.columns else [])
    for _, block in out.groupby("_block", sort=False):
        block = block.sort_values(sort_cols)
        anchor_price = None
        for idx in block.index:
            price = out.at[idx, "price_kes"]
            if anchor_price is None or price > anchor_price * (1 + price_tolerance):
                anchor_price = price
                group_ids[idx] = next_group
                next_group += 1
            else:
                group_ids[idx] = next_group - 1
                is_dup[idx] = True

    out["dup_group_id"] = group_ids
    out["is_duplicate"] = is_dup
    return out.drop(columns="_block")


def census_table(
    df: pd.DataFrame,
    town_col: str = "town",
    type_col: str = "property_type",
    min_listings: int = 300,
) -> pd.DataFrame:
    """Clean, non-duplicate sale listings per town x property type, plus the
    expansion gate. Run this on the cleaned data to decide which towns to include."""
    d = df
    if "is_duplicate" in d.columns:
        d = d[~d["is_duplicate"]]
    pivot = (
        d.groupby([town_col, type_col]).size().unstack(fill_value=0)
    )
    pivot["total"] = pivot.sum(axis=1)
    pivot["passes_gate"] = pivot["total"] >= min_listings
    return pivot.sort_values("total", ascending=False)
