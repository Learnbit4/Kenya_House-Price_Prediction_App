# Kenyan House Price Estimator

Asking-price estimator for Kenyan residential sale listings. Full plan: [docs/spec.md](docs/spec.md).

> Outputs estimate **asking prices**, not transaction prices.

## Setup (Windows)
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install -e . --no-deps
copy .env.example .env      # then edit DATABASE_URL
python scripts\check_db.py  # confirms the three tables exist
pytest                      # all tests should pass
```
Create the database and tables first: `CREATE DATABASE kenya_housing CHARACTER SET utf8mb4;` then run `sql/schema.sql`.
Before scraping, set a real contact email in the `user_agent` in `config.yaml`.

## Layout
- `config.yaml`: cleaning thresholds, FX rate (placeholder), expansion gate, scraping settings
- `sql/schema.sql`: MySQL schema
- `src/kh/parsing.py`: price, area, land-size, property-type and amenity parsers
- `src/kh/cleaning.py`: filters, deduplication, listing census
- `src/kh/fetcher.py`: robots-aware, rate-limited, cache-first fetcher
- `src/kh/db.py`: connection and raw-listing storage
- `src/kh/geo.py`: haversine distance
- `tests/`: unit tests (no network or database needed)

## Status
M0 scaffold done. Next: M1 listing census (needs portal scrapers).
