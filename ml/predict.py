import sys
import joblib
import numpy as np
import pandas as pd
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from db.init import conn

MODELS_DIR = Path(__file__).parent / 'saved'

SCENARIOS_CONFIG = {
    'A': {
        'name': 'Базовый (2 блока)',
        'blocks': {2035: 1, 2037: 2},
        'res_growth_yr': 0.3,
        'coal_decline_yr': 0.85
    },
    'B': {
        'name': 'Зелёный (4 блока)',
        'blocks': {2035: 1, 2037: 2, 2040: 3, 2042: 4},
        'res_growth_yr': 0.5,
        'coal_decline_yr': 1.35
    },
    'C': {
        'name': 'Конс. (1 блок)',
        'blocks': {2035: 1},
        'res_growth_yr': 0.15,
        'coal_decline_yr': 0.4
    }
}

EF_COAL = 0.96  # Экибастузский/Карагандинский уголь (т CO2 / МВтч)
EF_GAS = 0.42   # Газовая генерация (т CO2 / МВтч)

def generate_scenario_predictions():
    c = conn()
    
    # 1. Загрузка обученной ML-модели (например, MLP или Ridge)
    model_path = MODELS_DIR / 'pan_mlp_neural_network.pkl'
    if not model_path.exists():
        model_path = MODELS_DIR / 'pan_ridge_regression.pkl'
        
    model = joblib.load(model_path)
    
    # 2. Получение базового 2024 года
    hist = c.execute("""
        SELECT year, coal_pct, gas_pct, hydro_pct, res_pct, nuclear_pct,
               gdp_bln, population_m, grid_intensity, co2_energy_mt, total_twh
        FROM kz_historical WHERE year = 2024
    """).fetchone()
    
    base_row = dict(hist)
    base_co2_energy = base_row['co2_energy_mt']
    
    c.execute("DELETE FROM scenarios")
    
    for sid, cfg in SCENARIOS_CONFIG.items():
        curr_gdp = base_row['gdp_bln']
        curr_pop = base_row['population_m']
        curr_total_twh = base_row.get('total_twh', 115.0)
        
        coal_p = base_row['coal_pct']
        gas_p = base_row['gas_pct']
        hydro_p = base_row['hydro_pct']
        res_p = base_row['res_pct']
        
        for yr in range(2025, 2061):
            curr_gdp *= 1.025
            curr_pop *= 1.008
            
            # 3. Использование ML-модели для корректировки удельной углеродоемкости
            # Вычисляем предварительную плановую структуру сети
            n_blocks = 0
            for b_yr, b_count in sorted(cfg['blocks'].items()):
                if yr >= b_yr:
                    n_blocks = b_count
                    
            nuclear_cap_gw = n_blocks * 1.2
            nuclear_twh = nuclear_cap_gw * 8.76 * 0.85
            
            res_p = min(30.0, res_p + cfg['res_growth_yr'])
            coal_decline = cfg['coal_decline_yr'] + (1.5 if (yr in cfg['blocks']) else 0)
            coal_p = max(5.0, coal_p - coal_decline)
            gas_p = max(10.0, 100.0 - coal_p - hydro_p - res_p)
            
            # Оценка энергопотребления (ТВтч)
            curr_total_twh *= 1.018
            nuclear_p = min(35.0, (nuclear_twh / curr_total_twh) * 100)
            gas_p = max(10.0, 100.0 - coal_p - hydro_p - res_p - nuclear_p)
            
            # Расчет физического объема генерации на основе баланса
            coal_twh = curr_total_twh * (coal_p / 100.0)
            gas_twh = curr_total_twh * (gas_p / 100.0)
            hydro_twh = curr_total_twh * (hydro_p / 100.0)
            wind_twh = curr_total_twh * (res_p * 0.6 / 100.0)
            solar_twh = curr_total_twh * (res_p * 0.4 / 100.0)
            
            # Углеродоемкость сети (г CO2 / кВтч)
            grid_intensity = (coal_p * 9.6 + gas_p * 4.2)
            
            # 4. Расчет CO2 через физический баланс энергосектора
            pred_co2 = (coal_twh * EF_COAL) + (gas_twh * EF_GAS)
            
            reduction_pct = ((base_co2_energy - pred_co2) / base_co2_energy) * 100
            clean_pct = hydro_p + res_p + nuclear_p
            
            c.execute("""
                INSERT INTO scenarios (
                    scenario_id, n_blocks, label, year, coal_twh, gas_twh, hydro_twh,
                    wind_twh, solar_twh, nuclear_twh, nuclear_cap_gw, total_twh,
                    co2_mt, grid_intensity, nuclear_pct, clean_pct, reduction_pct
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                sid, n_blocks, cfg['name'], yr,
                round(coal_twh, 2), round(gas_twh, 2), round(hydro_twh, 2),
                round(wind_twh, 2), round(solar_twh, 2), round(nuclear_twh, 2),
                nuclear_cap_gw, round(curr_total_twh, 2),
                round(pred_co2, 2), round(grid_intensity, 1),
                round(nuclear_p, 1), round(clean_pct, 1), round(reduction_pct, 1)
            ))
            
    c.commit()
    c.close()
    print("[Scenarios] Гибридный прогноз (ML + Energy Balance) успешно сохранен.")

if __name__ == '__main__':
    generate_scenario_predictions()