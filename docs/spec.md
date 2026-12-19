# Kenyan House Price Estimator: Spec v2

## 1. Objective
Build an end-to-end **asking-price estimator for Kenyan residential sale listings**, trained on listings I collect and clean myself. Deployed as a live app with a price range, the top drivers of each estimate, and an honest signal of how much data backs the town being queried.

**This estimates asking prices, not transaction prices.** The app and README must say so.

**Learning goals:** messy data cleaning, unit normalization, leak-free validation, gradient-boosted trees, uncertainty estimation, SHAP explainability, deployment.

## 2. Scope
| Tier | Coverage | Gate to include |
|---|---|---|
| 1 | Nairobi metro: Nairobi, Kiambu, Ruiru, Syokimau, Rongai and similar commuter areas | Phase 1 default |
| 2 | Mombasa, Nakuru, Kisumu, Eldoret | At least 300 clean sale listings per town (starting guess; revisit after the census) |
| 3 | Other towns | Only if data exists. No schema work done in advance |

**Out of scope for v1:** rentals (separate model, separate target, later), land-only listings, commercial property, all 47 counties.

## 3. Stack (matched to the AI Engineer Roadmap)
- **Now (Phases 2, 3, 5):** Python, pandas, MySQL, scikit-learn, XGBoost, Matplotlib/Seaborn
- **Short add-ons (not on the roadmap):** SHAP, quantile or conformal intervals, scraping (requests/BeautifulSoup or Playwright), Streamlit
- **Later (Phases 16 to 18):** FastAPI, Docker, MLflow
- LightGBM or CatBoost only if time remains after XGBoost is solid

## 4. Data Rules
1. **Sale listings only** in the v1 model. Rentals are never mixed into the sale target.
2. **Raw layer is immutable.** Store every scrape untouched in `raw_listings`. Clean data lives in a separate table.
3. **property_type** is a mandatory categorical: `apartment`, `townhouse`, `standalone_house`, `bungalow`, `maisonette`, `villa`, `penthouse`, `studio`. Portals label these inconsistently: derive from title + description by rules, and hand-audit a sample of at least 100 rows.
4. **Currency:** convert USD asking prices with an explicit `usd_to_kes_rate` column (record the rate used).
5. **Area units:** keep `floor_area_sqm` (1 sq ft = 0.092903 m²) strictly separate from `land_size_acres` (convert fractions like 1/8 acre and sqm to decimal acres).
6. **Junk filters** live in a config file, not hard-coded: starting values `floor_area_sqm` 20 to 3000, `price_kes` 1M to 1B. Revisit using price-per-sqm outliers after EDA.
7. **Age of property** is not a required input. Measure its actual missingness; if any portal supplies it, keep it as an optional feature with a missing flag (XGBoost handles NaN natively).
8. **Deduplication happens before any train/test split.** Key on normalized (`location_id`, `property_type`, `bedrooms`, `bathrooms`, `floor_area_sqm`) plus a price tolerance of a few percent, not exact `price_kes`, so reposts at slightly different prices are caught. Keep a `dup_group_id` for grouped CV.
9. **Text features:** extract amenity flags by regex from title and description (including variants: "SQ", "DSQ", "servant quarter"). **Mask all numbers and prices** in text before extraction to prevent leakage.
10. **Listing date** (`listed_at` or `scraped_at`) is mandatory, since asking prices drift over time.
11. **Compliance:** check each portal's terms and robots.txt, rate-limit requests, and never store agent names, phone numbers or emails (Kenya Data Protection Act 2019).

## 5. Database Schema (MySQL)
```sql
CREATE TABLE dim_locations (
  location_id        INT AUTO_INCREMENT PRIMARY KEY,
  county_code        TINYINT UNSIGNED NOT NULL,
  county_name        VARCHAR(50)  NOT NULL,
  constituency_name  VARCHAR(80)  NULL,
  ward_name          VARCHAR(80)  NULL,
  neighborhood_name  VARCHAR(100) NOT NULL,
  latitude           DECIMAL(9,6) NULL,   -- neighborhood centroid unless geocoded
  longitude          DECIMAL(9,6) NULL,
  urban_center_name  VARCHAR(60)  NOT NULL, -- the market this area belongs to, e.g. 'Nairobi CBD'
  center_lat         DECIMAL(9,6) NOT NULL,
  center_lon         DECIMAL(9,6) NOT NULL,
  UNIQUE KEY uq_loc (county_code, neighborhood_name)
);

CREATE TABLE raw_listings (
  raw_id            BIGINT AUTO_INCREMENT PRIMARY KEY,
  source            VARCHAR(40)  NOT NULL,
  source_listing_id VARCHAR(80)  NOT NULL,
  url               VARCHAR(500) NOT NULL,
  scraped_at        DATETIME     NOT NULL,
  raw_payload       JSON         NOT NULL,
  UNIQUE KEY uq_raw (source, source_listing_id, scraped_at)
);

CREATE TABLE property_listings (
  listing_id        BIGINT AUTO_INCREMENT PRIMARY KEY,
  raw_id            BIGINT NOT NULL,
  location_id       INT    NULL,
  transaction_type  ENUM('sale','rent') NOT NULL,
  property_type     VARCHAR(30) NOT NULL,
  bedrooms          TINYINT UNSIGNED NULL,
  bathrooms         TINYINT UNSIGNED NULL,
  parking_slots     TINYINT UNSIGNED NULL,
  floor_area_sqm    DECIMAL(10,2) NULL,
  land_size_acres   DECIMAL(10,4) NULL,
  price_kes         BIGINT NOT NULL,
  usd_to_kes_rate   DECIMAL(8,4) NULL,
  listed_at         DATE NULL,
  scraped_at        DATETIME NOT NULL,
  title             VARCHAR(300) NULL,
  description       TEXT NULL,
  has_dsq TINYINT(1) DEFAULT 0, is_gated_community TINYINT(1) DEFAULT 0,
  all_ensuite TINYINT(1) DEFAULT 0, has_borehole TINYINT(1) DEFAULT 0,
  has_backup_generator TINYINT(1) DEFAULT 0, has_swimming_pool TINYINT(1) DEFAULT 0,
  has_elevator TINYINT(1) DEFAULT 0,
  dup_group_id      BIGINT NULL,
  is_duplicate      TINYINT(1) DEFAULT 0,
  FOREIGN KEY (raw_id) REFERENCES raw_listings(raw_id),
  FOREIGN KEY (location_id) REFERENCES dim_locations(location_id),
  INDEX idx_loc_type (location_id, property_type),
  INDEX idx_dup (dup_group_id)
);
```
Populate `dim_locations` only for towns that pass their tier gate. Distance features are measured to the area's own `urban_center`, so a Kiambu listing is measured to Nairobi CBD, not Kiambu town.

## 6. Features
- **Categorical:** `property_type`, `neighborhood_name`, `town` (a town/market-level column derived from `urban_center_name`; add only once more than one town is in the data)
- **Structural:** `bedrooms`, `bathrooms`, `parking_slots`, `floor_area_sqm`, `land_size_acres`
- **Spatial:** `distance_to_center_km` (haversine to the area's urban center), `distance_to_major_corridor_km`, and lat/lon only if real geocoding exists; otherwise they duplicate neighborhood
- **Amenities (0/1):** `has_dsq`, `is_gated_community`, `all_ensuite`, `has_borehole`, `has_backup_generator`, `has_swimming_pool`, `has_elevator`
- **Time:** `listing_month` or equivalent, used for the time split and as a drift check
- Do not include columns that are constant in the training data (for example `county_name` while Nairobi-only).
- Neighborhood encoding: out-of-fold target encoding with smoothing, computed strictly inside CV folds.

**Target:** `log_price_kes = np.log(price_kes)`. Report metrics back in KES.

## 7. Validation Protocol
1. **Baselines first:** (a) linear regression, (b) neighborhood median price per sqm × floor area. The boosted model must clearly beat both or the project has no result.
2. **Grouped CV** with `GroupKFold` on `dup_group_id` so near-duplicates never straddle train and test.
3. **Time-based holdout:** train on older listings, test on the newest.
4. **Leave-one-town-out** (once Tier 2 exists): train without a town, test on it. Report the drop honestly.
5. **Metrics:** primary median absolute percentage error (MdAPE); also MAE and RMSE in KES, plus error broken down by price band, property type and town.
6. Touch the final test set once, after tuning is finished.

## 8. Uncertainty and Explainability
- Predict a **range**, not a single number: quantile regression (10th and 90th percentile) or conformal prediction. Check empirical coverage on held-out data.
- **SHAP** for global importance and a per-prediction explanation in the app.
- The app shows a **data-density note** per town (number of training listings) and widens or flags estimates for thin towns.

## 9. Milestones and Exit Gates
| # | Milestone | Exit gate | Roadmap link |
|---|---|---|---|
| M0 | Repo, environment, config file, MySQL schema | Tables created, config loads | Phases 1, 3 |
| M1 | **Listing census:** count listings per town × property type per portal | Go/no-go table per town | Phase 2 |
| M2 | Ingestion: scraper for 1 to 2 portals → `raw_listings` | At least 2,000 raw Nairobi-metro rows, rate-limited | Phase 2 |
| M3 | Cleaning: parse, normalize, filter, dedupe → `property_listings` | Data-quality report, 100-row hand audit passes | Phase 2 |
| M4 | EDA and baselines | Baseline metrics recorded | Phases 2, 5 |
| M5 | XGBoost with grouped + time CV and tuning | Beats both baselines on held-out data | **Phase 5 capstone** |
| M6 | Intervals, SHAP, error analysis write-up | Interval coverage verified | Add-ons |
| M7 | Streamlit app, deployed with a public link | Live URL works | Phase 23 |
| M8 | FastAPI + Docker + MLflow rebuild of the serving layer | Containerized and tracked | Phases 16 to 18 |
| M9 | Tier 2 towns, each only if its gate is met | Leave-one-town-out results documented | Phase 21 |

## 10. Definition of Done
- Live deployed app with a public URL
- README stating clearly that outputs are asking-price estimates, with baselines, validation protocol, metrics and known failure cases
- Reproducible pipeline (one command from raw data to trained model) with basic tests on the parsing and unit-conversion functions
- A written error-analysis case study for the portfolio and LinkedIn
