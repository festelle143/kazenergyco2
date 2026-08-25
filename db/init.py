import sqlite3, math, random
from pathlib import Path

DB = Path(__file__).parent / 'kazenergy.db'

def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c

def init(force=False):
    if force and DB.exists():
        DB.unlink()
    c = conn()
    c.executescript(Path(__file__).parent.joinpath('schema.sql').read_text())
    _hist(c); _rad(c); _red(c); _scen(c); _kpi(c)
    c.commit(); c.close()
    print("DB ready:", DB)

KZ = [
    (2000,48.2,14.1,7.8,0.0,0.0,70.5,68.4,20.0,11.1,0.1,0.0,52.1,135.2,789,18.3,14.89,2400),
    (2001,49.1,14.6,8.0,0.0,0.0,72.1,68.1,20.2,11.1,0.1,0.0,52.8,133.8,771,22.1,14.87,2700),
    (2002,49.8,15.1,8.5,0.0,0.0,73.8,67.5,20.5,11.5,0.1,0.0,53.2,131.4,758,24.6,14.87,3300),
    (2003,51.2,15.8,8.2,0.0,0.0,75.8,67.5,20.8,10.8,0.1,0.0,54.6,138.6,785,30.8,14.90,3600),
    (2004,53.1,16.4,8.6,0.0,0.0,78.5,67.6,20.9,11.0,0.1,0.0,56.3,144.3,786,43.2,15.01,4200),
    (2005,52.6,17.2,8.9,0.1,0.0,79.2,66.4,21.7,11.2,0.2,0.0,57.8,152.1,788,57.1,15.15,4820),
    (2006,55.3,17.8,9.0,0.1,0.0,82.6,66.9,21.5,10.9,0.2,0.0,60.1,158.4,797,81.0,15.28,5280),
    (2007,57.4,18.4,9.2,0.2,0.0,85.6,67.0,21.5,10.7,0.2,0.0,62.4,163.2,797,104.8,15.42,6600),
    (2008,59.1,19.2,9.5,0.2,0.0,88.4,66.9,21.7,10.7,0.2,0.0,64.8,172.8,806,132.2,15.57,8500),
    (2009,56.8,18.8,9.8,0.3,0.0,86.1,65.9,21.8,11.4,0.4,0.0,62.1,161.4,791,115.3,16.09,14000),
    (2010,57.3,18.4,9.2,0.4,0.0,85.7,66.9,21.5,10.7,0.6,0.0,63.2,166.3,800,148.0,16.32,17800),
    (2011,59.2,19.1,9.4,0.5,0.0,88.6,66.8,21.6,10.6,0.7,0.0,65.4,174.2,802,192.6,16.56,19451),
    (2012,60.1,19.5,9.5,0.6,0.0,90.1,66.7,21.6,10.5,0.8,0.0,66.8,180.1,805,208.0,16.79,20900),
    (2013,62.4,20.1,9.8,0.7,0.0,93.4,66.8,21.5,10.5,0.9,0.0,68.9,188.4,811,236.6,17.04,22451),
    (2014,64.8,21.2,9.9,0.8,0.1,97.2,66.7,21.8,10.2,1.0,0.0,70.1,193.6,816,221.4,17.29,23128),
    (2015,66.8,21.6,10.6,1.1,0.2,101.0,66.1,21.4,10.5,1.4,0.0,72.4,196.8,808,184.4,17.54,23800),
    (2016,68.1,21.9,10.4,1.3,0.3,103.1,66.0,21.2,10.1,1.8,0.0,73.6,200.4,814,137.3,17.79,24575),
    (2017,69.8,22.4,10.6,1.5,0.5,105.4,66.2,21.2,10.1,2.1,0.0,74.8,204.1,818,163.7,18.04,23321),
    (2018,71.2,23.4,10.5,1.8,0.7,108.6,65.6,21.5,9.7,2.5,0.0,76.2,209.8,812,179.3,18.32,21705),
    (2019,71.2,23.4,10.5,2.1,0.9,108.6,65.6,21.5,9.7,3.1,0.0,76.0,208.5,800,181.7,18.59,22808),
    (2020,68.5,21.8,9.8,2.4,1.0,104.2,65.7,20.9,9.4,3.5,0.0,70.4,193.4,770,171.1,18.78,19477),
    (2021,72.1,22.4,9.6,2.7,1.1,108.5,66.4,20.6,8.8,3.8,0.0,74.8,205.2,783,197.1,19.01,21819),
    (2022,74.3,23.1,9.3,3.5,1.4,112.5,66.0,20.5,8.3,4.4,0.0,82.0,218.6,811,220.6,19.40,21227),
    (2023,76.8,23.7,9.2,4.1,1.8,115.3,66.6,20.5,8.0,4.9,0.0,86.2,228.0,839,264.2,19.90,21383),
    (2024,73.2,27.1,9.5,5.2,2.1,117.5,62.3,23.1,8.1,6.2,0.0,87.4,228.0,821,260.0,20.10,22808),
]

def _hist(c):
    if c.execute("SELECT COUNT(*) FROM kz_historical").fetchone()[0]: return
    c.executemany("INSERT OR REPLACE INTO kz_historical VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", KZ)

def _rad(c):
    if c.execute("SELECT COUNT(*) FROM radiation_monitoring").fetchone()[0]: return
    random.seed(42)
    rows=[]
    stations=[('Улькен',44.352,73.982),('Балхаш',46.848,74.995),('Конаев',43.853,77.064)]
    for yr in range(2020,2025):
        for mo in range(1,13):
            for nm,la,lo in stations:
                v=round(max(0.10,0.1258+0.004*math.sin(2*math.pi*(mo-3)/12)+random.gauss(0,0.003)),4)
                rows.append((yr,mo,nm,la,lo,v))
    c.executemany("INSERT INTO radiation_monitoring(year,month,station,lat,lon,radiation_usv) VALUES(?,?,?,?,?,?)",rows)
    # Дозовые профили GPM нормальная эксплуатация
    gpm=[]
    Q=1.2e9; u=3.5; H=80; sig_y0=80; sig_z0=40
    for d in [0.5,1,2,5,10,20,30,50]:
        x=d*1000
        sig_y=sig_y0*(x/1000)**0.9; sig_z=sig_z0*(x/1000)**0.8
        C=Q/(2*math.pi*sig_y*sig_z*u)*math.exp(-0.5*(H/sig_z)**2)
        dose=round(C*1e-9*8760*3600*1000,6)
        gpm.append(('normal_operation',d,dose))
    c.executemany("INSERT INTO dose_profiles(profile_type,distance_km,dose_msv_year) VALUES(?,?,?)",gpm)

def _red(c):
    if c.execute("SELECT COUNT(*) FROM reduction_summary").fetchone()[0]: return
    E=87.4; T=228.0; GI=821.0; cap=1.151; kiom=0.87
    rows=[]
    for n in range(1,9):
        gw=round(n*cap,3); twh=round(gw*kiom*8.76,2)
        saved=round(twh*(0.820-0.012),2)
        new_e=round(max(0,E-saved),2)
        rows.append((n,gw,twh,saved,round(saved/E*100,1),round(saved/T*100,1),
                     round(new_e/117.5*1e6,0)))
    c.executemany("INSERT OR REPLACE INTO reduction_summary VALUES(?,?,?,?,?,?,?)",rows)

PLANS={
    'A':dict(n=2,label='Базовый (2 блока)',starts=[2036,2040],cr=0.30),
    'B':dict(n=4,label='Зелёный (4 блока)',starts=[2035,2038,2043,2048],cr=0.65),
    'C':dict(n=1,label='Консервативный (1 блок)',starts=[2038],cr=0.10),
}

def _scen_rows(sid,p):
    rows=[]; cap=0
    b0={'coal':73.2,'gas':27.1,'hydro':9.5,'wind':5.2,'solar':2.1}
    EF={'coal':0.820,'gas':0.490,'hydro':0.004,'wind':0.007,'solar':0.041,'npp':0.012}
    base=117.5; gr=0.022
    for yr in range(2025,2061):
        for s in p['starts']:
            if yr==s: cap+=1.151
        t=yr-2024; tot=round(base*(1+gr)**t,1)
        npp=round(cap*0.87*8.76,1)
        cr_f=min(p['cr']*(yr-2024)/36,p['cr'])
        coal=round(max(0,b0['coal']*(1+gr)**t*(1-cr_f)),1)
        hydro=round(b0['hydro']*(1+gr)**t*0.8,1)
        wind=round(b0['wind']*(1+gr)**t*1.5,1)
        solar=round(b0['solar']*(1+gr)**t*2.0,1)
        gas=round(max(0,tot-coal-hydro-wind-solar-npp),1)
        co2=round(coal*EF['coal']+gas*EF['gas']+hydro*EF['hydro']+wind*EF['wind']+solar*EF['solar']+npp*EF['npp'],1)
        gi=round(co2*1e12/(tot*1e9)) if tot>0 else 0
        np_pct=round(npp/tot*100,1) if tot>0 else 0
        cl_pct=round((hydro+wind+solar+npp)/tot*100,1) if tot>0 else 0
        red=round((87.4-co2)/87.4*100,1)
        rows.append((sid,p['n'],p['label'],yr,coal,gas,hydro,wind,solar,npp,round(cap,3),tot,co2,gi,np_pct,cl_pct,red))
    return rows

def _scen(c):
    if c.execute("SELECT COUNT(*) FROM scenarios").fetchone()[0]: return
    for sid,p in PLANS.items():
        c.executemany("""INSERT INTO scenarios
            (scenario_id,n_blocks,label,year,coal_twh,gas_twh,hydro_twh,wind_twh,solar_twh,
             nuclear_twh,nuclear_cap_gw,total_twh,co2_mt,grid_intensity,nuclear_pct,clean_pct,reduction_pct)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", _scen_rows(sid,p))

def _kpi(c):
    c.execute("DELETE FROM kpi")
    data=[('co2_total',228.0,'МтCO2','Суммарные выбросы CO2','stable',0.0),
          ('co2_energy',87.4,'МтCO2','CO2 энергосектора','down',-0.6),
          ('grid_intensity',821.0,'г/кВтч','Углеродоёмкость сети','down',-18.0),
          ('coal_pct',62.3,'%','Доля угля','down',-4.3),
          ('res_pct',14.5,'%','Доля ВИЭ','up',+2.2),
          ('total_twh',117.5,'ТВтч','Выработка электроэнергии','up',+2.0),
          ('uranium_t',22808,'т/год','Добыча урана','up',+889.0),
          ('gdp',260.0,'млрд USD','ВВП Казахстана','down',-4.2)]
    c.executemany("INSERT INTO kpi VALUES(?,?,?,?,?,?)",data)

if __name__=='__main__':
    init(force=True)
    c=conn()
    for t in ['kz_historical','scenarios','radiation_monitoring','reduction_summary','model_metrics']:
        print(f"  {t}: {c.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]}")
    c.close()
