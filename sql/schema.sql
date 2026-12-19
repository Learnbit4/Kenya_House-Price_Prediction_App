CREATE TABLE dim_locations (
  location_id        INT AUTO_INCREMENT PRIMARY KEY,
  county_code        TINYINT UNSIGNED NOT NULL,
  county_name        VARCHAR(50)  NOT NULL,
  constituency_name  VARCHAR(80)  NULL,
  ward_name          VARCHAR(80)  NULL,
  neighborhood_name  VARCHAR(100) NOT NULL,
  latitude           DECIMAL(9,6) NULL,
  longitude          DECIMAL(9,6) NULL,
  urban_center_name  VARCHAR(60)  NOT NULL,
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
