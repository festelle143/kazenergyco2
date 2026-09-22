CREATE TABLE IF NOT EXISTS kz_historical (
    year INTEGER PRIMARY KEY,
    coal_twh REAL, gas_twh REAL, hydro_twh REAL,
    wind_twh REAL, solar_twh REAL, total_twh REAL,
    coal_pct REAL, gas_pct REAL, hydro_pct REAL,
    res_pct REAL, nuclear_pct REAL,
    co2_energy_mt REAL, co2_total_mt REAL,
    grid_intensity REAL, gdp_bln REAL, population_m REAL, uranium_t REAL
);

CREATE TABLE IF NOT EXISTS model_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    model_name TEXT,
    train_rmse REAL, test_rmse REAL,
    rmse_ci_low REAL, rmse_ci_high REAL,
    train_r2 REAL, test_r2 REAL,
    test_mae REAL, test_mape REAL,
    cv_rmse_mean REAL, cv_rmse_std REAL,
    panel_rmse REAL, panel_r2 REAL,
    panel_rmse_ci_low REAL, panel_rmse_ci_high REAL,
    improvement_pct REAL,
    dm_stat_vs_naive REAL, dm_pval_vs_naive REAL,
    dm_stat_vs_kz REAL, dm_pval_vs_kz REAL
);

CREATE TABLE IF NOT EXISTS loco_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    excluded_country TEXT,
    model_name TEXT,
    panel_rmse REAL,
    improvement_pct REAL
);

CREATE TABLE IF NOT EXISTS ohe_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    model_name TEXT,
    encoding_type TEXT, -- 'Categorical_ID' vs 'One_Hot_Encoding'
    panel_rmse REAL,
    panel_r2 REAL
);

CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    model_name TEXT, year INTEGER, predicted REAL,
    actual REAL, residual REAL, mode TEXT
);

CREATE TABLE IF NOT EXISTS scenarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scenario_id TEXT, n_blocks INTEGER, label TEXT, year INTEGER,
    coal_twh REAL, gas_twh REAL, hydro_twh REAL,
    wind_twh REAL, solar_twh REAL,
    nuclear_twh REAL, nuclear_cap_gw REAL, total_twh REAL,
    co2_mt REAL, grid_intensity REAL,
    nuclear_pct REAL, clean_pct REAL, reduction_pct REAL
);

CREATE TABLE IF NOT EXISTS radiation_monitoring (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    year INTEGER, month INTEGER, station TEXT,
    lat REAL, lon REAL, radiation_usv REAL
);

CREATE TABLE IF NOT EXISTS dose_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_type TEXT, distance_km REAL, dose_msv_year REAL
);

CREATE TABLE IF NOT EXISTS reduction_summary (
    n_blocks INTEGER PRIMARY KEY,
    nuclear_cap_gw REAL, nuclear_twh_yr REAL,
    co2_saved_mt REAL, reduction_pct_energy REAL,
    reduction_pct_total REAL, grid_intensity_new REAL
);

CREATE TABLE IF NOT EXISTS kpi (
    key TEXT PRIMARY KEY, value REAL, unit TEXT,
    label TEXT, trend TEXT, delta REAL
);