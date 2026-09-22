import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from db.init import conn

CHARTS = Path(__file__).parent / 'static' / 'charts'
CHARTS.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    'figure.facecolor': 'white', 'axes.facecolor': '#F8F9FA',
    'axes.edgecolor': '#CCCCCC', 'text.color': '#1a1a1a',
    'axes.labelcolor': '#1a1a1a', 'axes.titlecolor': '#1a1a1a',
    'xtick.color': '#555', 'ytick.color': '#555',
    'axes.grid': True, 'grid.color': '#E5E5E5', 'grid.linewidth': 0.6,
    'legend.facecolor': 'white', 'figure.dpi': 120,
    'savefig.dpi': 150, 'savefig.facecolor': 'white',
    'savefig.bbox': 'tight', 'font.family': 'DejaVu Sans',
    'axes.titlesize': 12, 'axes.labelsize': 10, 'legend.fontsize': 9,
})

def _q(sql, *args):
    c = conn()
    rows = c.execute(sql, args).fetchall()
    c.close()
    return [dict(r) for r in rows]

def gen_co2_history():
    rows = _q("SELECT year,co2_total_mt,co2_energy_mt,grid_intensity FROM kz_historical ORDER BY year")
    yr  = [r['year'] for r in rows]
    co2 = [r['co2_total_mt'] for r in rows]
    co2e= [r['co2_energy_mt'] for r in rows]
    gi  = [r['grid_intensity'] for r in rows]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.2))
    ax1.fill_between(yr, co2, alpha=0.15, color='#C0392B')
    ax1.plot(yr, co2, 'o-', color='#C0392B', lw=2, ms=4, label='Суммарный CO2')
    ax1.plot(yr, co2e,'s--', color='#E67E22', lw=1.5, ms=4, label='Энергосектор')
    ax1.set_title('Выбросы CO2 Казахстана, МтCO2'); ax1.set_ylabel('МтCO2'); ax1.legend()
    ax1.spines['top'].set_visible(False); ax1.spines['right'].set_visible(False)

    ax2.plot(yr, gi, 'o-', color='#E67E22', lw=2, ms=4)
    ax2.axhline(436, color='#27AE60', ls='--', lw=1.5, label='Мировой ср. 436')
    ax2.axhline(200, color='#2980B9', ls=':', lw=1.8, label='Цель NDC 200')
    ax2.set_title('Углеродоёмкость сети, г CO2/кВтч'); ax2.set_ylabel('г/кВтч'); ax2.legend()
    ax2.spines['top'].set_visible(False); ax2.spines['right'].set_visible(False)

    plt.tight_layout()
    fig.savefig(CHARTS / 'co2_history.png'); plt.close()

def gen_generation():
    hist = _q("SELECT year,coal_twh,gas_twh,hydro_twh,wind_twh,solar_twh FROM kz_historical ORDER BY year")
    yr   = [r['year'] for r in hist]
    fig, ax = plt.subplots(figsize=(12, 4))
    bot = np.zeros(len(yr))
    for key, lbl, col in [('coal_twh','Уголь','#7F8C8D'),('gas_twh','Газ','#BDC3C7'),
                           ('hydro_twh','Гидро','#2980B9'),('wind_twh','Ветер','#27AE60'),
                           ('solar_twh','Солнце','#F39C12')]:
        v = np.array([r[key] for r in hist])
        ax.bar(yr, v, bottom=bot, label=lbl, color=col, width=0.8)
        bot += v
    ax.set_title('Структура электрогенерации Казахстана, ТВтч'); ax.set_ylabel('ТВтч')
    ax.legend(ncol=5)
    ax.spines['top'].set_visible(False); ax.spines['right'].set_visible(False)
    plt.tight_layout(); fig.savefig(CHARTS / 'generation.png'); plt.close()

def gen_models():
    mr = _q("SELECT model_name,test_rmse,test_r2,panel_rmse,panel_r2,improvement_pct FROM model_metrics ORDER BY test_rmse")
    if not mr: return
    names    = [r['model_name'] for r in mr]
    kz_rmse  = [r['test_rmse']  or 0 for r in mr]
    pan_rmse = [r['panel_rmse'] or 0 for r in mr]
    imp      = [r['improvement_pct'] or 0 for r in mr]

    fig, axes = plt.subplots(1, 3, figsize=(16, 5.5))
    cols0 = ['#1E8449' if i == 0 else '#5D6D7E' if i < 5 else '#922B21' for i in range(len(names))]
    bars = axes[0].barh(names, kz_rmse, color=cols0, alpha=0.85, height=0.62)
    axes[0].set_title('Test RMSE KZ-only')
    axes[0].set_xlabel('RMSE, МтCO2')
    for b, v in zip(bars, kz_rmse):
        axes[0].text(v + 0.3, b.get_y() + b.get_height()/2, f'{v:.2f}', va='center', fontsize=9)
    axes[0].spines['top'].set_visible(False); axes[0].spines['right'].set_visible(False)

    x = np.arange(len(names)); w = 0.38
    axes[1].bar(x - w/2, kz_rmse,  w, label='KZ-only',   color='#C0392B', alpha=0.82)
    axes[1].bar(x + w/2, pan_rmse, w, label='Панельная', color='#1E8449', alpha=0.82)
    axes[1].set_xticks(x)
    axes[1].set_xticklabels([n.replace(' ', '\n') for n in names], fontsize=7.5)
    axes[1].set_title('RMSE: KZ-only vs Панель')
    axes[1].set_ylabel('RMSE, МтCO2')
    axes[1].legend(fontsize=9)
    axes[1].spines['top'].set_visible(False); axes[1].spines['right'].set_visible(False)

    cols2 = ['#1E8449' if v > 0 else '#C0392B' for v in imp]
    bars3 = axes[2].barh(names, imp, color=cols2, alpha=0.85, height=0.62)
    axes[2].axvline(0, color='#555', lw=0.8)
    axes[2].set_title('Transfer Learning: улучшение RMSE %')
    for b, v in zip(bars3, imp):
        axes[2].text(v + 0.5 if v >= 0 else v - 0.5, b.get_y() + b.get_height()/2,
                     f'{v:+.1f}%', va='center', ha='left' if v >= 0 else 'right', fontsize=9)
    axes[2].spines['top'].set_visible(False); axes[2].spines['right'].set_visible(False)

    plt.tight_layout()
    fig.savefig(CHARTS / 'models.png'); plt.close()

def gen_predictions():
    preds = _q("SELECT model_name, year, predicted, actual FROM predictions WHERE mode='kz_only' ORDER BY model_name, year")
    actual_by_yr = {}
    by_m = {}
    for p in preds:
        actual_by_yr[p['year']] = p['actual']
        by_m.setdefault(p['model_name'], []).append((p['year'], p['predicted']))
    yrs_te = sorted(actual_by_yr.keys())
    if not yrs_te: return

    fig, ax = plt.subplots(figsize=(11, 4.5))
    ax.plot(yrs_te, [actual_by_yr[y] for y in yrs_te], 'ks-', lw=2.5, ms=8, label='Факт', zorder=10)
    colors = ['#1E8449','#2980B9','#8E44AD','#E67E22','#C0392B',
              '#7F8C8D','#17A589','#D35400','#884EA0','#1A5276']
    for i, (nm, pts) in enumerate(sorted(by_m.items())):
        pp = sorted([(y, p) for y, p in pts if y in yrs_te])
        if pp:
            ax.plot([p[0] for p in pp], [p[1] for p in pp], 'o--', color=colors[i % len(colors)],
                    lw=1.2, ms=5, label=nm[:18], alpha=0.85)
    ax.set_title('Предсказания моделей vs факт (тест 2020-2024)')
    ax.set_ylabel('МтCO2')
    ax.legend(fontsize=8, ncol=2)
    ax.spines['top'].set_visible(False); ax.spines['right'].set_visible(False)
    plt.tight_layout(); fig.savefig(CHARTS / 'predictions.png'); plt.close()

def gen_scenarios():
    hist = _q("SELECT year,co2_energy_mt,grid_intensity FROM kz_historical WHERE year>=2010")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))
    ax1.plot([r['year'] for r in hist], [r['co2_energy_mt'] for r in hist], 'ks-', lw=2, ms=5, label='Факт 2010-2024', zorder=5)
    ax2.plot([r['year'] for r in hist], [r['grid_intensity'] for r in hist], 'ks-', lw=2, ms=5, label='Факт 2010-2024', zorder=5)
    
    SC = {'A': ('#2980B9', '--', 'Базовый (2 блока)'),
          'B': ('#1E8449', '-',  'Зелёный (4 блока)'),
          'C': ('#C0392B', ':',  'Конс. (1 блок)')}
    for sid, (col, ls, lbl) in SC.items():
        r = _q(f"SELECT year,co2_mt,grid_intensity FROM scenarios WHERE scenario_id='{sid}' ORDER BY year")
        lw = 2.5 if sid == 'B' else 1.8
        ax1.plot([x['year'] for x in r], [x['co2_mt'] for x in r], color=col, lw=lw, ls=ls, label=lbl)
        ax2.plot([x['year'] for x in r], [x['grid_intensity'] for x in r], color=col, lw=lw, ls=ls, label=lbl)
    
    ax1.axhline(43.7, color='#E74C3C', ls='-.', lw=1.5, label='Цель NDC -50%')
    ax2.axhline(200,  color='#1E8449', ls='--', lw=1.8, label='Цель 200 г/кВтч')
    for a in [ax1, ax2]:
        a.legend(fontsize=8)
        a.spines['top'].set_visible(False)
        a.spines['right'].set_visible(False)
    ax1.set_title('CO2 энергосектора по сценариям, МтCO2')
    ax1.set_ylabel('МтCO2'); ax1.set_xlim(2010, 2060)
    ax2.set_title('Углеродоёмкость по сценариям, г/кВтч')
    ax2.set_ylabel('г/кВтч'); ax2.set_xlim(2025, 2060)
    plt.tight_layout(); fig.savefig(CHARTS / 'scenarios.png'); plt.close()

def gen_reduction():
    rd = _q("SELECT n_blocks,co2_saved_mt,reduction_pct_energy,grid_intensity_new FROM reduction_summary ORDER BY n_blocks")
    if not rd: return
    ns    = [r['n_blocks'] for r in rd]
    rpe   = [r['reduction_pct_energy'] for r in rd]
    gi_n  = [r['grid_intensity_new'] for r in rd]
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.5))
    bar_c = ['#E74C3C' if n == 1 else '#E67E22' if n == 2 else '#1E8449' if n <= 4 else '#2980B9' for n in ns]
    bars = ax1.bar(ns, rpe, color=bar_c, alpha=0.85, width=0.6)
    for b, v in zip(bars, rpe):
        ax1.text(b.get_x() + b.get_width()/2, b.get_height() + 0.4, f'{v}%', ha='center', fontsize=9, fontweight='bold')
    ax1.axhline(50, color='#C0392B', ls='--', lw=1.5, label='NDC цель -50%')
    ax1.set_xlabel('Количество блоков ВВЭР-1200')
    ax1.set_ylabel('Снижение CO2 энергосектора, %')
    ax1.set_title('Снижение CO2 при N блоках (от 2024 г.)')
    ax1.legend(); ax1.set_xticks(ns)
    ax1.spines['top'].set_visible(False); ax1.spines['right'].set_visible(False)

    ax2.plot(ns, gi_n, 'o-', color='#2980B9', lw=2, ms=8)
    ax2.axhline(821, color='#C0392B', ls='--', lw=1.5, label='Текущий 821 г/кВтч')
    ax2.axhline(200, color='#1E8449', ls=':', lw=1.8, label='Цель 200 г/кВтч')
    for x, y in zip(ns, gi_n):
        ax2.annotate(f'{int(y)}', xy=(x, y), xytext=(0, 8), textcoords='offset points', ha='center', fontsize=8)
    ax2.set_xlabel('Количество блоков'); ax2.set_ylabel('г CO2/кВтч')
    ax2.set_title('Углеродоёмкость при N блоках')
    ax2.legend(); ax2.set_xticks(ns)
    ax2.spines['top'].set_visible(False); ax2.spines['right'].set_visible(False)
    plt.tight_layout(); fig.savefig(CHARTS / 'reduction.png'); plt.close()

def gen_radiation():
    rad  = _q("SELECT year,month,radiation_usv FROM radiation_monitoring WHERE station='Улькен' ORDER BY year,month")
    dose = _q("SELECT distance_km,dose_msv_year FROM dose_profiles WHERE profile_type='normal_operation' ORDER BY distance_km")
    yf   = [r['year'] + r['month']/12 for r in rad]
    vals = [r['radiation_usv'] for r in rad]
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.5))
    ax1.plot(yf, vals, 'o-', color='#2980B9', lw=1.5, ms=3, alpha=0.8)
    ax1.axhline(0.5, color='#C0392B', ls='--', lw=2, label='Лимит МАГАТЭ 0.5 мкЗв/ч')
    ax1.fill_between(yf, vals, alpha=0.12, color='#2980B9')
    mn = float(np.mean(vals))
    ax1.axhline(mn, color='#1E8449', ls=':', lw=1.5, label=f'Среднее {mn:.4f}')
    ax1.set_title('Радиационный фон Улькен, мкЗв/ч (2020-2024)')
    ax1.set_ylabel('мкЗв/ч'); ax1.legend()
    ax1.spines['top'].set_visible(False); ax1.spines['right'].set_visible(False)

    if dose:
        dist = [r['distance_km'] for r in dose]
        dv   = [r['dose_msv_year'] for r in dose]
        ax2.semilogy(dist, dv, 'o-', color='#1E8449', lw=2, ms=7)
        ax2.axhline(1.0, color='#C0392B', ls='--', lw=2, label='Лимит МАГАТЭ 1 мЗв/год')
        ax2.set_title('Дозовый профиль ВВЭР-1200 (GPM)')
        ax2.set_ylabel('Доза мЗв/год (log)'); ax2.set_xlabel('Расстояние, км')
        ax2.legend(); ax2.grid(True, which='both', alpha=0.4)
        ax2.spines['top'].set_visible(False); ax2.spines['right'].set_visible(False)
    plt.tight_layout(); fig.savefig(CHARTS / 'radiation.png'); plt.close()

def gen_scenarios():
    # Фактические данные 2010-2024
    hist = _q("SELECT year, co2_energy_mt, grid_intensity FROM kz_historical WHERE year >= 2010 ORDER BY year")
    hist_yr = [r['year'] for r in hist]
    hist_co2 = [r['co2_energy_mt'] for r in hist]
    hist_gi = [r['grid_intensity'] for r in hist]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 5.5))

    # Левый график: CO2 энергосектора
    ax1.plot(hist_yr, hist_co2, 'ks-', lw=2, ms=5, label='Факт 2010-2024', zorder=5)

    # Правый график: Углеродоёмкость
    # Отобразим исторический отрезок 2025 для корректной стыковки
    
    SC_STYLES = {
        'A': {'col': '#2B7BBA', 'ls': '--', 'lw': 2.0, 'lbl': 'Базовый (2 блока)'},
        'B': {'col': '#1E8449', 'ls': '-',  'lw': 2.5, 'lbl': 'Зелёный (4 блока)'},
        'C': {'col': '#C0392B', 'ls': ':',  'lw': 2.2, 'lbl': 'Конс. (1 блок)'}
    }

    for sid, st in SC_STYLES.items():
        rows = _q("SELECT year, co2_mt, grid_intensity FROM scenarios WHERE scenario_id=? ORDER BY year", sid)
        yrs = [r['year'] for r in rows]
        co2_vals = [r['co2_mt'] for r in rows]
        gi_vals = [r['grid_intensity'] for r in rows]

        # Соединяем точку 2024 с прогнозом 2025
        x_co2 = [hist_yr[-1]] + yrs
        y_co2 = [hist_co2[-1]] + co2_vals
        
        ax1.plot(x_co2, y_co2, color=st['col'], ls=st['ls'], lw=st['lw'], label=st['lbl'])
        ax2.plot(yrs, gi_vals, color=st['col'], ls=st['ls'], lw=st['lw'], label=st['lbl'])

    # Целевые линии NDC и МАГАТЭ/Зеленого перехода
    ax1.axhline(43.7, color='#E74C3C', ls='-.', lw=1.5, label='Цель NDC -50%')
    ax2.axhline(200, color='#1E8449', ls='--', lw=1.8, label='Цель 200 г/кВтч')

    # Настройки стилей левого графика
    ax1.set_title('CO2 энергосектора по сценариям, МтCO2', fontsize=13, pad=10)
    ax1.set_ylabel('МтCO2', fontsize=11)
    ax1.set_xlim(2010, 2060)
    ax1.set_ylim(38, 152)
    ax1.legend(loc='upper left', frameon=True, facecolor='white', edgecolor='none')
    ax1.spines['top'].set_visible(False)
    ax1.spines['right'].set_visible(False)

    # Настройки стилей правого графика
    ax2.set_title('Углеродоёмкость по сценариям, г/кВтч', fontsize=13, pad=10)
    ax2.set_ylabel('г/кВтч', fontsize=11)
    ax2.set_xlim(2025, 2060)
    ax2.set_ylim(160, 880)
    ax2.legend(loc='upper right', frameon=True, facecolor='white', edgecolor='none')
    ax2.spines['top'].set_visible(False)
    ax2.spines['right'].set_visible(False)

    plt.tight_layout()
    fig.savefig(CHARTS / 'scenarios.png', dpi=200)
    plt.close()
    print("[Charts] График сценариев обновлен.")

def gen_all():
    gen_co2_history()
    gen_generation()
    gen_models()        
    gen_predictions()  
    gen_scenarios()
    gen_reduction()
    gen_radiation()
    gen_scenarios()
    print("[Charts] Все графики обновлены.")

if __name__ == '__main__':
    gen_all()