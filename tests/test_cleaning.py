import pandas as pd
from kh.cleaning import apply_filters, dedupe, census_table
from kh.config import load_config
from kh.geo import haversine_km


def _row(**kw):
    base = dict(transaction_type="sale", property_type="apartment", price_kes=10_000_000,
                floor_area_sqm=100.0, location_id=1, bedrooms=3, bathrooms=2,
                scraped_at=pd.Timestamp("2026-12-01"))
    base.update(kw)
    return base


def test_filters():
    cfg = load_config()
    df = pd.DataFrame([
        _row(),
        _row(transaction_type="rent"),
        _row(property_type="land"),
        _row(price_kes=500_000),
        _row(price_kes=5_000_000_000),
        _row(floor_area_sqm=5.0),
        _row(floor_area_sqm=None),   # missing area is kept
    ])
    clean, report = apply_filters(df, cfg)
    assert len(clean) == 2
    assert report["dropped_not_sale"] == 1
    assert report["dropped_bad_property_type"] == 1
    assert report["dropped_price_out_of_range"] == 2
    assert report["dropped_area_out_of_range"] == 1


def test_dedupe_price_tolerance():
    df = pd.DataFrame([
        _row(price_kes=10_000_000),
        _row(price_kes=10_200_000),   # within 3% of the anchor: duplicate
        _row(price_kes=14_000_000),   # same specs, very different price: separate
        _row(location_id=2),          # different location: separate
    ])
    out = dedupe(df, price_tolerance=0.03)
    assert out["is_duplicate"].sum() == 1
    assert out["dup_group_id"].nunique() == 3
    dup_rows = out[out["is_duplicate"]]
    assert dup_rows.iloc[0]["price_kes"] == 10_200_000


def test_census_gate():
    df = pd.DataFrame(
        [{"town": "Nairobi", "property_type": "apartment", "is_duplicate": False}] * 4
        + [{"town": "Nakuru", "property_type": "apartment", "is_duplicate": False}] * 2
        + [{"town": "Nakuru", "property_type": "apartment", "is_duplicate": True}] * 5
    )
    t = census_table(df, min_listings=3)
    assert bool(t.loc["Nairobi", "passes_gate"]) is True
    assert bool(t.loc["Nakuru", "passes_gate"]) is False
    assert t.loc["Nakuru", "total"] == 2  # duplicates excluded


def test_haversine_nairobi_mombasa():
    # Nairobi CBD to Mombasa is roughly 440 km as the crow flies.
    d = haversine_km(-1.2864, 36.8172, -4.0435, 39.6682)
    assert 420 < d < 470
