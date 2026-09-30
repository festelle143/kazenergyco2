import sys, warnings
import numpy as np
import pandas as pd
from pathlib import Path
from scipy import stats

warnings.filterwarnings('ignore')
sys.path.insert(0, str(Path(__file__).parent.parent))

from sklearn.linear_model import Ridge, LassoCV, ElasticNetCV, BayesianRidge, HuberRegressor, LinearRegression
from sklearn.ensemble import (RandomForestRegressor, ExtraTreesRegressor,
                               GradientBoostingRegressor, HistGradientBoostingRegressor)
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.base import clone, BaseEstimator, RegressorMixin
from sklearn.model_selection import TimeSeriesSplit, cross_val_score
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
import joblib

from db.init import conn

MODELS_DIR = Path(__file__).parent / 'saved'
MODELS_DIR.mkdir(exist_ok=True)

class PersistenceForecast(BaseEstimator, RegressorMixin):

    def __init__(self, lag_idx=9):
        self.lag_idx = lag_idx

    def fit(self, X, y):
        return self

    def predict(self, X):
        return X[:, self.lag_idx]

class AutoARIMABaseline(BaseEstimator, RegressorMixin):
    """1-Step-Ahead Rolling ARIMA(1,1,0) Baseline"""
    def __init__(self, lag_idx=9, order=(1, 1, 0)):
        self.lag_idx = lag_idx
        self.order = order

    def fit(self, X, y):
        if X.shape[1] > 10 and np.any(X[:, 1] == 0):
            kz_mask = (X[:, 1] == 0)
            self.y_train_ = np.asarray(y[kz_mask], dtype=float).tolist()
        else:
            self.y_train_ = np.asarray(y, dtype=float).tolist()
        return self

    def predict(self, X):
        X = np.asarray(X, dtype=float)
        n = len(X)
        preds = []
        history = getattr(self, 'y_train_', []).copy()
        
        for i in range(n):
            if i > 0:
                history.append(X[i - 1, self.lag_idx])
            
            try:
                from statsmodels.tsa.arima.model import ARIMA
                if len(history) > 3:
                    model = ARIMA(history, order=self.order).fit()
                    fc = float(model.forecast(steps=1)[0])
                else:
                    fc = X[i, self.lag_idx]
            except Exception:
                # Безопасный фолбэк на лаг (lag1), если ARIMA не сработала или библиотека отсутствует
                fc = history[-1] if len(history) > 0 else X[i, self.lag_idx]
                
            preds.append(fc)
            
        return np.array(preds)

PANEL = [
    (2000,'KZ',68.4,20.0,11.1,0.1,0.0,18.3,14.89,789,135.2),
    (2001,'KZ',68.1,20.2,11.1,0.1,0.0,22.1,14.87,771,133.8),
    (2002,'KZ',67.5,20.5,11.5,0.1,0.0,24.6,14.87,758,131.4),
    (2003,'KZ',67.5,20.8,10.8,0.1,0.0,30.8,14.90,785,138.6),
    (2004,'KZ',67.6,20.9,11.0,0.1,0.0,43.2,15.01,786,144.3),
    (2005,'KZ',66.4,21.7,11.2,0.2,0.0,57.1,15.15,788,152.1),
    (2006,'KZ',66.9,21.5,10.9,0.2,0.0,81.0,15.28,797,158.4),
    (2007,'KZ',67.0,21.5,10.7,0.2,0.0,104.8,15.42,797,163.2),
    (2008,'KZ',66.9,21.7,10.7,0.2,0.0,132.2,15.57,806,172.8),
    (2009,'KZ',65.9,21.8,11.4,0.4,0.0,115.3,16.09,791,161.4),
    (2010,'KZ',66.9,21.5,10.7,0.6,0.0,148.0,16.32,800,166.3),
    (2011,'KZ',66.8,21.6,10.6,0.7,0.0,192.6,16.56,802,174.2),
    (2012,'KZ',66.7,21.6,10.5,0.8,0.0,208.0,16.79,805,180.1),
    (2013,'KZ',66.8,21.5,10.5,0.9,0.0,236.6,17.04,811,188.4),
    (2014,'KZ',66.7,21.8,10.2,1.0,0.0,221.4,17.29,816,193.6),
    (2015,'KZ',66.1,21.4,10.5,1.4,0.0,184.4,17.54,808,196.8),
    (2016,'KZ',66.0,21.2,10.1,1.8,0.0,137.3,17.79,814,200.4),
    (2017,'KZ',66.2,21.2,10.1,2.1,0.0,163.7,18.04,818,204.1),
    (2018,'KZ',65.6,21.5,9.7,2.5,0.0,179.3,18.32,812,209.8),
    (2019,'KZ',65.6,21.5,9.7,3.1,0.0,181.7,18.59,800,208.5),
    (2020,'KZ',65.7,20.9,9.4,3.5,0.0,171.1,18.78,770,193.4),
    (2021,'KZ',66.4,20.6,8.8,3.8,0.0,197.1,19.01,783,205.2),
    (2022,'KZ',66.0,20.5,8.3,4.4,0.0,220.6,19.40,811,218.6),
    (2023,'KZ',66.6,20.5,8.0,4.9,0.0,264.2,19.90,839,228.0),
    (2024,'KZ',62.3,23.1,8.1,6.2,0.0,260.0,20.10,821,228.0),
    (1973,'FR',28.1,11.3,27.8,0.2,8.2,205.4,52.3,732,498.4),
    (1980,'FR',13.1,12.4,26.8,0.4,40.4,690.2,53.9,471,393.6),
    (1990,'FR',7.2,10.8,15.2,1.2,60.9,1266.9,56.7,364,347.8),
    (2000,'FR',6.2,12.4,15.6,2.1,58.9,1362.8,59.0,392,378.1),
    (2010,'FR',4.6,13.2,14.4,5.1,60.5,2650.0,62.8,370,362.4),
    (2020,'FR',1.8,9.8,13.1,12.6,62.3,2636.0,67.4,241,264.8),
    (2023,'FR',1.4,8.6,13.1,16.8,57.1,3031.0,68.2,233,265.3),
    (1975,'FI',12.1,10.4,52.8,0.8,0.0,16.2,4.7,842,53.4),
    (1980,'FI',9.4,8.6,48.8,1.1,19.2,29.8,4.8,712,46.8),
    (1990,'FI',9.6,8.1,35.2,2.1,33.1,64.3,5.0,618,43.6),
    (2000,'FI',7.2,8.4,28.6,4.8,45.2,121.6,5.2,463,40.8),
    (2010,'FI',6.4,7.6,24.8,8.4,46.2,247.9,5.4,397,36.1),
    (2020,'FI',2.4,5.8,21.2,16.8,52.8,271.9,5.5,252,24.9),
    (2023,'FI',1.4,4.8,19.2,20.4,63.8,290.4,5.6,213,22.4),
    (1972,'SE',14.2,8.4,52.8,0.4,1.7,37.7,8.1,714,78.1),
    (1980,'SE',8.2,6.8,44.6,0.8,23.4,129.8,8.3,581,60.1),
    (1990,'SE',5.8,5.6,38.4,2.1,57.4,256.6,8.5,431,48.2),
    (2000,'SE',4.1,5.2,34.6,4.8,58.6,256.0,8.9,378,46.1),
    (2010,'SE',3.2,4.2,30.4,8.6,53.3,488.4,9.4,317,40.2),
    (2020,'SE',1.2,3.4,25.8,20.4,33.4,541.0,10.4,187,27.1),
    (2023,'SE',0.8,2.8,23.6,26.2,30.8,597.1,10.6,148,22.8),
    (1975,'DE',38.2,12.4,12.2,0.4,10.4,456.8,79.8,870,768.2),
    (1985,'DE',32.4,12.8,11.2,0.8,26.2,659.5,77.3,789,698.4),
    (2000,'DE',26.4,14.8,9.6,4.8,28.6,1949.2,82.2,672,792.1),
    (2010,'DE',22.4,13.8,8.4,10.4,23.4,3417.1,81.8,586,729.4),
    (2020,'DE',11.4,11.2,7.2,24.4,14.2,3889.5,83.2,376,513.2),
    (2023,'DE',8.2,9.6,6.8,28.4,0.0,4456.3,84.4,348,472.1),
    (2010,'BY',4.2,68.4,0.8,2.4,0.0,54.7,9.49,821,68.4),
    (2019,'BY',4.4,64.2,1.3,4.8,0.0,63.2,9.41,804,72.1),
    (2020,'BY',4.2,63.8,1.4,5.2,0.0,60.3,9.38,798,68.2),
    (2021,'BY',3.8,58.4,1.3,5.8,8.6,68.2,9.40,742,62.4),
    (2022,'BY',3.2,52.1,1.4,6.4,15.3,72.8,9.39,674,56.8),
    (2023,'BY',2.8,44.6,1.4,7.2,28.4,76.1,9.34,536,48.4),
    (2024,'BY',2.4,40.2,1.5,7.8,31.2,79.3,9.32,481,44.2),
]

COLS = ['year','country','coal_pct','gas_pct','hydro_pct','res_pct','nuclear_pct',
        'gdp_bln','population_m','grid_intensity','co2_total_mt']
FEATS_KZ  = ['year','coal_pct','gas_pct','hydro_pct','res_pct','nuclear_pct',
             'gdp_bln','population_m','grid_intensity','lag1','lag2','lag3']
FEATS_PAN = ['year','cc','coal_pct','gas_pct','hydro_pct','res_pct','nuclear_pct',
             'gdp_bln','population_m','grid_intensity','lag1','lag2','lag3']
CC = {'KZ':0, 'FR':1, 'FI':2, 'SE':3, 'DE':4, 'BY':5}

def _build():
    df = pd.DataFrame(PANEL, columns=COLS)
    df['cc'] = df['country'].map(CC)
    df = df.sort_values(['country','year']).reset_index(drop=True)
    for k, n in [('lag1',1), ('lag2',2), ('lag3',3)]:
        df[k] = df.groupby('country')['co2_total_mt'].shift(n)
    return df.dropna().reset_index(drop=True)


def bootstrap_rmse_ci(y_true, y_pred, n_boot=1000, seed=42):
    """Calculates 95% Bootstrap Confidence Interval for RMSE"""
    np.random.seed(seed)
    n = len(y_true)
    if n < 2:
        val = float(np.sqrt(mean_squared_error(y_true, y_pred)))
        return val, val
    
    rmses = []
    for _ in range(n_boot):
        idx = np.random.choice(n, size=n, replace=True)
        yt, yp = y_true[idx], y_pred[idx]
        rmses.append(np.sqrt(mean_squared_error(yt, yp)))
    return float(np.percentile(rmses, 2.5)), float(np.percentile(rmses, 97.5))

def diebold_mariano_test(y_true, y_pred1, y_pred2, h=1):
    
    e1 = (y_true - y_pred1) ** 2
    e2 = (y_true - y_pred2) ** 2
    d = e1 - e2
    n = len(d)
    mean_d = np.mean(d)
    var_d = np.var(d, ddof=1)
    
    if var_d == 0 or np.isnan(var_d):
        return 0.0, 1.0
        
    dm_stat = mean_d / np.sqrt(var_d / n)
    harvey_factor = np.sqrt((n + 1 - 2*h + h*(h - 1)/n) / n)
    dm_stat_corrected = dm_stat * harvey_factor
    p_val = 2 * (1 - stats.t.cdf(np.abs(dm_stat_corrected), df=n-1))
    return float(dm_stat_corrected), float(p_val)

def get_mdefs(seed=42):
    return [
    ("Naive Persistence",   PersistenceForecast(lag_idx=9)),
    ("Linear Trend",        Pipeline([('sc',StandardScaler()),('m',LinearRegression())])),
    ("AutoARIMA Baseline",  AutoARIMABaseline(lag_idx=9)),
    ("Ridge Regression",    Pipeline([('sc',StandardScaler()),('m',Ridge(alpha=0.1, random_state=seed))])),
    ("Lasso Regression",    Pipeline([('sc',StandardScaler()),('m',LassoCV(alphas=np.logspace(-4, 1, 50), cv=5, random_state=seed))])),
    ("ElasticNet",          Pipeline([('sc',StandardScaler()),('m',ElasticNetCV(l1_ratio=[.1, .5, .7, .9, .95, .99], cv=5))])),
    ("Bayesian Ridge",      Pipeline([('sc',StandardScaler()),('m',BayesianRidge())])),
    ("Huber Regressor",     Pipeline([('sc',StandardScaler()),('m',HuberRegressor(epsilon=1.35,max_iter=500))])),
    ("Random Forest",       RandomForestRegressor(n_estimators=300,max_depth=6,min_samples_leaf=2,random_state=seed,n_jobs=-1)),
    ("Extra Trees",         ExtraTreesRegressor(n_estimators=300,max_depth=6,min_samples_leaf=2,random_state=seed,n_jobs=-1)),
    ("Gradient Boosting",   GradientBoostingRegressor(n_estimators=200,max_depth=3,learning_rate=0.05,subsample=0.85,random_state=seed)),
    ("HistGradientBoosting",HistGradientBoostingRegressor(max_iter=300,max_depth=4,learning_rate=0.05,random_state=seed)),
    ("MLP Neural Network",  Pipeline([('sc',StandardScaler()),('m',MLPRegressor(hidden_layer_sizes=(64,32,16),activation='relu',solver='lbfgs',max_iter=3000,alpha=0.05,random_state=seed))])),
]
MDEFS = get_mdefs(seed=42)

def train_all():
    df = _build()
    kz = df[df['country']=='KZ'].reset_index(drop=True)
    n_te = 5
    n_tr = len(kz) - n_te

    Xkz = kz[FEATS_KZ].values.astype(float)
    ykz = kz['co2_total_mt'].values.astype(float)
    yrs = kz['year'].values[n_tr:]

    kz_te_global = df[(df['country']=='KZ')].tail(n_te).index.tolist()
    max_train_year = kz['year'].iloc[n_tr - 1]
    pan_tr_mask = df[(df['year'] <= max_train_year) & (~df.index.isin(kz_te_global))].index.tolist()

    Xpan_tr = df.loc[pan_tr_mask, FEATS_PAN].values.astype(float)
    ypan_tr = df.loc[pan_tr_mask, 'co2_total_mt'].values.astype(float)
    Xkz_pan = df.loc[kz_te_global, FEATS_PAN].values.astype(float)
    ytest = df.loc[kz_te_global, 'co2_total_mt'].values.astype(float)

    c = conn()
    c.execute("""CREATE TABLE IF NOT EXISTS multi_seed_metrics (
                    model_name TEXT,
                    scenario TEXT,
                    mean_rmse REAL,
                    std_rmse REAL,
                    rmse_formatted TEXT
                )""")
    c.execute("DELETE FROM model_metrics")
    c.execute("DELETE FROM predictions")
    c.execute("DELETE FROM loco_metrics")
    c.execute("DELETE FROM ohe_metrics")
    c.execute("DELETE FROM multi_seed_metrics")

    print(f"{'Model':<22}{'KZ_RMSE [95% CI]':>22} | {'Pan_RMSE [95% CI]':>22}{'Imp%':>7}{'DM p-val':>10}")
    print('-'*86)

    idx_kz_lag = FEATS_KZ.index('lag1')   
    idx_pan_lag = FEATS_PAN.index('lag1')

    naive_m = PersistenceForecast(lag_idx=idx_kz_lag)
    naive_m.fit(Xkz[:n_tr], ykz[:n_tr])
    pkz_naive = naive_m.predict(Xkz[n_tr:])

    

    for name, mdef in MDEFS:
        mkz = clone(mdef)
        if hasattr(mkz, 'lag_idx'):
            mkz.lag_idx = idx_kz_lag
        mkz.fit(Xkz[:n_tr], ykz[:n_tr])
        pkz = mkz.predict(Xkz[n_tr:])

        kz_rmse = float(np.sqrt(mean_squared_error(ykz[n_tr:], pkz)))
        kz_ci_low, kz_ci_high = bootstrap_rmse_ci(ykz[n_tr:], pkz)
        kz_r2 = float(r2_score(ykz[n_tr:], pkz))
        kz_mae = float(mean_absolute_error(ykz[n_tr:], pkz))
        kz_mape = float(np.mean(np.abs((ykz[n_tr:] - pkz) / (ykz[n_tr:] + 1e-9))) * 100)

        tr_rmse = float(np.sqrt(mean_squared_error(ykz[:n_tr], mkz.predict(Xkz[:n_tr]))))
        tr_r2 = float(r2_score(ykz[:n_tr], mkz.predict(Xkz[:n_tr])))

        tscv = TimeSeriesSplit(n_splits=3)
        try:
            cv = -cross_val_score(clone(mdef), Xkz[:n_tr], ykz[:n_tr], cv=tscv, scoring='neg_root_mean_squared_error')
            cv_mean, cv_std = float(cv.mean()), float(cv.std())
        except Exception:
            cv_mean, cv_std = 0.0, 0.0

        mpan = clone(mdef)
        if hasattr(mpan, 'lag_idx'):
            mpan.lag_idx = idx_pan_lag
        mpan.fit(Xpan_tr, ypan_tr)
        ppan = mpan.predict(Xkz_pan)

        pan_rmse = float(np.sqrt(mean_squared_error(ytest, ppan)))
        pan_ci_low, pan_ci_high = bootstrap_rmse_ci(ytest, ppan)
        pan_r2 = float(r2_score(ytest, ppan))
        imp = round((kz_rmse - pan_rmse) / kz_rmse * 100, 1) if kz_rmse > 0 else 0.0

        dm_stat_naive, dm_pval_naive = diebold_mariano_test(ytest, ppan, pkz_naive)
        dm_stat_kz, dm_pval_kz = diebold_mariano_test(ytest, ppan, pkz)

        kz_str = f"{kz_rmse:.2f} [{kz_ci_low:.1f}-{kz_ci_high:.1f}]"
        pan_str = f"{pan_rmse:.2f} [{pan_ci_low:.1f}-{pan_ci_high:.1f}]"
        print(f"{name:<22}{kz_str:>22} | {pan_str:>22}{imp:>+7.1f}%{dm_pval_naive:>10.4f}")

        slug = name.lower().replace(' ', '_')
        joblib.dump(mkz, MODELS_DIR / f'kz_{slug}.pkl')
        joblib.dump(mpan, MODELS_DIR / f'pan_{slug}.pkl')

        c.execute("""INSERT INTO model_metrics
            (model_name, train_rmse, test_rmse, rmse_ci_low, rmse_ci_high,
             train_r2, test_r2, test_mae, test_mape, cv_rmse_mean, cv_rmse_std,
             panel_rmse, panel_r2, panel_rmse_ci_low, panel_rmse_ci_high,
             improvement_pct, dm_stat_vs_naive, dm_pval_vs_naive, dm_stat_vs_kz, dm_pval_vs_kz)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (name, round(tr_rmse,4), round(kz_rmse,4), round(kz_ci_low,4), round(kz_ci_high,4),
             round(tr_r2,4), round(kz_r2,4), round(kz_mae,4), round(kz_mape,3),
             round(cv_mean,4), round(cv_std,4),
             round(pan_rmse,4), round(pan_r2,4), round(pan_ci_low,4), round(pan_ci_high,4),
             imp, round(dm_stat_naive,4), round(dm_pval_naive,4), round(dm_stat_kz,4), round(dm_pval_kz,4)))

        for yr, pp, pk, act in zip(yrs, ppan, pkz, ykz[n_tr:]):
            c.execute("INSERT INTO predictions(model_name,year,predicted,actual,residual,mode) VALUES(?,?,?,?,?,?)",
                (name, int(yr), round(float(pp),2), round(float(act),2), round(float(act-pp),2), 'panel'))
            c.execute("INSERT INTO predictions(model_name,year,predicted,actual,residual,mode) VALUES(?,?,?,?,?,?)",
                (name, int(yr), round(float(pk),2), round(float(act),2), round(float(act-pk),2), 'kz_only'))

    print("\n" + "="*86)
    print("Запуск Multi-Seed Experiment (30 seeds) для Target-Only и Panel Transfer...")
    print("="*86)
    
    num_seeds = 30
    scenarios = [
        ("Target-Only", Xkz[:n_tr], ykz[:n_tr], Xkz[n_tr:], ykz[n_tr:], idx_kz_lag),
        ("Panel Transfer", Xpan_tr, ypan_tr, Xkz_pan, ytest, idx_pan_lag)
    ]
    
    for sc_name, X_tr, y_tr, X_te, y_te, lag_i in scenarios:
        seed_results = {}
        for s in range(1, num_seeds + 1):
            mdefs_s = get_mdefs(seed=s)
            for name, mdef in mdefs_s:
                if name not in seed_results:
                    seed_results[name] = []
                m = clone(mdef)
                if hasattr(m, 'lag_idx'):
                    m.lag_idx = lag_i
                m.fit(X_tr, y_tr)
                preds = m.predict(X_te)
                rmse = float(np.sqrt(mean_squared_error(y_te, preds)))
                seed_results[name].append(rmse)
        
        print(f"\nРезультаты [{sc_name}]:")
        for name, rmses in seed_results.items():
            mean_v = float(np.mean(rmses))
            std_v = float(np.std(rmses))
            fmt_v = f"{mean_v:.2f} ± {std_v:.2f}"
            print(f"  - {name:<22}: {fmt_v}")
            c.execute("""INSERT INTO multi_seed_metrics
                         (model_name, scenario, mean_rmse, std_rmse, rmse_formatted)
                         VALUES (?, ?, ?, ?, ?)""",
                      (name, sc_name, round(mean_v, 4), round(std_v, 4), fmt_v))
            
    donor_countries = ['FR', 'FI', 'SE', 'DE', 'BY']
    for country in donor_countries:
        loco_tr_mask = [i for i in pan_tr_mask if df.loc[i, 'country'] != country]
        Xloco_tr = df.loc[loco_tr_mask, FEATS_PAN].values.astype(float)
        yloco_tr = df.loc[loco_tr_mask, 'co2_total_mt'].values.astype(float)

        for name, mdef in MDEFS:
            if "Naive" in name or "ARIMA" in name: continue
            mloco = clone(mdef)
            mloco.fit(Xloco_tr, yloco_tr)
            ploco = mloco.predict(Xkz_pan)
            loco_rmse = float(np.sqrt(mean_squared_error(ytest, ploco)))
            
            r_kz = c.execute("SELECT test_rmse FROM model_metrics WHERE model_name=?", (name,)).fetchone()
            kz_b_rmse = r_kz[0] if r_kz else loco_rmse
            loco_imp = round((kz_b_rmse - loco_rmse) / kz_b_rmse * 100, 1)

            c.execute("INSERT INTO loco_metrics(excluded_country, model_name, panel_rmse, improvement_pct) VALUES(?,?,?,?)",
                      (country, name, round(loco_rmse, 4), loco_imp))

    df_ohe = pd.get_dummies(df, columns=['country'], drop_first=False)
    feats_ohe = [c for c in df_ohe.columns if c not in ['co2_total_mt', 'cc', 'country']]
    Xpan_ohe_tr = df_ohe.loc[pan_tr_mask, feats_ohe].values.astype(float)
    Xkz_ohe_te  = df_ohe.loc[kz_te_global, feats_ohe].values.astype(float)

    for name, mdef in MDEFS:
        if "Naive" in name or "ARIMA" in name: continue
        # Categorical ID
        r_pan = c.execute("SELECT panel_rmse, panel_r2 FROM model_metrics WHERE model_name=?", (name,)).fetchone()
        if r_pan:
            c.execute("INSERT INTO ohe_metrics(model_name, encoding_type, panel_rmse, panel_r2) VALUES(?,?,?,?)",
                      (name, 'Categorical_ID', r_pan[0], r_pan[1]))
        
        mohe = clone(mdef)
        mohe.fit(Xpan_ohe_tr, ypan_tr)
        pohe = mohe.predict(Xkz_ohe_te)
        ohe_rmse = float(np.sqrt(mean_squared_error(ytest, pohe)))
        ohe_r2 = float(r2_score(ytest, pohe))
        
        c.execute("INSERT INTO ohe_metrics(model_name, encoding_type, panel_rmse, panel_r2) VALUES(?,?,?,?)",
                  (name, 'One_Hot_Encoding', round(ohe_rmse, 4), round(ohe_r2, 4)))

    c.commit()
    c.close()
    print("\nTraining and statistical validation complete.")


if __name__ == '__main__':
    train_all()