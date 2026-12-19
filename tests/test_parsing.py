import pytest
from kh.parsing import (
    parse_price, to_kes, looks_like_rent, parse_floor_area_sqm, parse_land_size_acres,
    parse_bedrooms, classify_property_type, looks_like_land_only, mask_numbers,
    extract_amenity_flags,
)


def test_price_kes_formats():
    assert parse_price("KES 12,500,000").amount == 12_500_000
    assert parse_price("KSh 85,000,000").amount == 85_000_000
    assert parse_price("Ksh 12.5M").amount == 12_500_000
    assert parse_price("KES 1.2 Billion").amount == 1_200_000_000


def test_price_currency_detection():
    p = parse_price("USD 150,000")
    assert (p.amount, p.currency, p.currency_assumed) == (150_000, "USD", False)
    assert parse_price("$150,000").currency == "USD"
    bare = parse_price("12,500,000")
    assert bare.currency == "KES" and bare.currency_assumed is True
    assert parse_price("KES 9,000,000").currency_assumed is False


def test_price_missing():
    assert parse_price("Price on request") is None
    assert parse_price(None) is None


def test_to_kes():
    assert to_kes(100, "USD", 130.0) == 13_000
    assert to_kes(500, "KES", 130.0) == 500


def test_rent_detection():
    assert looks_like_rent("KES 85,000 per month")
    assert looks_like_rent("2 bedroom to let")
    assert not looks_like_rent("KES 12,500,000")


def test_floor_area_units():
    assert parse_floor_area_sqm("120 sqm") == 120
    assert parse_floor_area_sqm("150 m²") == 150
    assert parse_floor_area_sqm("1,200 sq ft") == pytest.approx(1200 * 0.092903)
    assert parse_floor_area_sqm("1200 sqft") == pytest.approx(111.4836)
    assert parse_floor_area_sqm("no size here") is None


def test_land_size():
    assert parse_land_size_acres("1/8 acre") == pytest.approx(0.125)
    assert parse_land_size_acres("1/4 acre") == pytest.approx(0.25)
    assert parse_land_size_acres("half an acre") == 0.5
    assert parse_land_size_acres("0.5 acres") == 0.5
    assert parse_land_size_acres("2 acres") == 2
    assert parse_land_size_acres("1 ha") == pytest.approx(2.47105)
    assert parse_land_size_acres("4047 sqm") == pytest.approx(1.0, abs=1e-3)
    assert parse_land_size_acres("nothing") is None


def test_fraction_is_not_misread_as_whole_number():
    # "1/8 acre" must not become 8 acres
    assert parse_land_size_acres("1/8 acre plot") != 8


def test_bedrooms():
    assert parse_bedrooms("4 Bedrooms") == 4
    assert parse_bedrooms("Studio") == 0
    assert parse_bedrooms(None) is None


def test_property_type():
    assert classify_property_type("4 bedroom townhouse for sale in Lavington") == "townhouse"
    assert classify_property_type("Penthouse in Kilimani") == "penthouse"
    assert classify_property_type("3 br maisonette Kiambu Road") == "maisonette"
    assert classify_property_type("2 bedroom apartment Westlands") == "apartment"
    assert classify_property_type("5 bedroom house in Karen") == "standalone_house"
    assert classify_property_type("Studio apartment") == "studio"
    assert classify_property_type("For sale", "Lovely bungalow on a quiet street") == "bungalow"


def test_land_only():
    assert looks_like_land_only("1/4 acre plot for sale in Kitengela")
    assert not looks_like_land_only("4 bedroom house on half an acre")


def test_mask_numbers_removes_prices():
    masked = mask_numbers("Reduced to KES 12,500,000! Only 3 units, 15M negotiable")
    assert not any(ch.isdigit() for ch in masked)
    assert "KES" not in masked


def test_amenities():
    flags = extract_amenity_flags(
        "5 bedroom house", "Gated community, all bedrooms ensuite, DSQ, borehole and generator, swimming pool, lift."
    )
    assert flags == {
        "has_dsq": 1, "is_gated_community": 1, "all_ensuite": 1, "has_borehole": 1,
        "has_backup_generator": 1, "has_swimming_pool": 1, "has_elevator": 1,
    }
    none = extract_amenity_flags("2 bedroom apartment", "Spacious 1,200 sq ft flat near the road.")
    assert sum(none.values()) == 0  # 'sq ft' must not trigger DSQ


def test_servant_quarter_variants():
    assert extract_amenity_flags(None, "with servant quarters")["has_dsq"] == 1
    assert extract_amenity_flags(None, "plus SQ")["has_dsq"] == 1
