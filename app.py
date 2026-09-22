import sys, os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from flask import Flask, render_template, request, jsonify, flash, redirect, url_for
from db.init import conn, init

app = Flask(__name__)
app.secret_key = 'kazenergy_2025'

def _ensure():
    db = Path('db/kazenergy.db')
    if not db.exists(): init()
    c = conn()
    n = c.execute("SELECT COUNT(*) FROM kz_historical").fetchone()[0]
    c.close()
    if n == 0: init(force=True)

_ensure()

def _q(sql, *a):
    c = conn(); rows = c.execute(sql, a).fetchall(); c.close()
    return [dict(r) for r in rows]

def _q1(sql, *a):
    c = conn(); r = c.execute(sql, a).fetchone(); c.close()
    return dict(r) if r else None

def _custom_calc(n_blocks, start_year, interval, coal_red_pct):
    EF={'coal':0.820,'gas':0.490,'hydro':0.004,'wind':0.007,'solar':0.041,'npp':0.012}
    cap_per=1.151; kiom=0.87; gr=0.022
    b={'coal':73.2,'gas':27.1,'hydro':9.5,'wind':5.2,'solar':2.1}
    base=117.5; base_co2=87.4; cr=coal_red_pct/100.0
    cap=0.0; rows=[]
    for year in range(2025,2061):
        for i in range(n_blocks):
            if year==start_year+i*interval: cap+=cap_per
        t=year-2024; total=round(base*(1+gr)**t,1)
        npp=round(cap*kiom*8.76,1)
        cr_f=min(cr*t/36,cr)
        coal=round(max(0,b['coal']*(1+gr)**t*(1-cr_f)),1)
        hydro=round(b['hydro']*(1+gr)**t*0.8,1)
        wind=round(b['wind']*(1+gr)**t*1.5,1)
        solar=round(b['solar']*(1+gr)**t*2.0,1)
        gas=round(max(0,total-coal-hydro-wind-solar-npp),1)
        co2=round(coal*EF['coal']+gas*EF['gas']+hydro*EF['hydro']+wind*EF['wind']+solar*EF['solar']+npp*EF['npp'],1)
        gi=round(co2*1e12/(total*1e9)) if total>0 else 0
        nuc_pct=round(npp/total*100,1) if total>0 else 0
        red=round((base_co2-co2)/base_co2*100,1)
        rows.append({'year':year,'co2':co2,'gi':gi,'cap':round(cap,3),'nuc_pct':nuc_pct,'coal':coal,'gas':gas,'total':total,'red':red})
    r50=next((r for r in rows if r['year']==2050),rows[-1])
    r60=next((r for r in rows if r['year']==2060),rows[-1])
    return {'n_blocks':n_blocks,'start_year':start_year,'interval':interval,'coal_reduction':coal_red_pct,
            'co2_2050':r50['co2'],'gi_2050':r50['gi'],'red_2050':r50['red'],'red_2060':r60['red'],
            'nuc_pct_2050':r50['nuc_pct'],'ndc_ok':r60['gi']<200,
            'rows':[r for r in rows if r['year']%5==0 or r['year']<=2027]}

@app.route('/')
def index():
    kpis_raw=_q("SELECT key,value,unit,label,trend,delta FROM kpi")
    cm={'co2_total':'red','co2_energy':'red','grid_intensity':'red','coal_pct':'red',
        'res_pct':'green','total_twh':'blue','uranium_t':'green','gdp':'amber'}
    for k in kpis_raw: k['color']=cm.get(k['key'],'blue')
    return render_template('index.html',kpis=kpis_raw,active='index')

@app.route('/history')
def history():
    rows=_q("SELECT * FROM kz_historical ORDER BY year")
    return render_template('history.html',rows=rows,active='history')

@app.route('/models')
def models_page():
    models=_q("SELECT * FROM model_metrics ORDER BY test_rmse")
    return render_template('models.html',models=models,active='models')

@app.route('/predictions')
def predictions_page():
    preds=_q("SELECT model_name,year,predicted,actual,residual FROM predictions WHERE mode='kz_only' ORDER BY model_name,year")
    by_m={}
    for p in preds: by_m.setdefault(p['model_name'],{})[p['year']]=p
    meta=_q("SELECT model_name,test_rmse FROM model_metrics ORDER BY test_rmse")
    result=[]
    for i,m in enumerate(meta):
        nm=m['model_name']
        errs=[abs(p['residual']) for p in by_m.get(nm,{}).values() if p.get('residual') is not None]
        result.append({'name':nm,'preds':by_m.get(nm,{}),'max_err':max(errs) if errs else 0,'best':i==0})
    return render_template('predictions.html',models=result,active='predictions')

@app.route('/panel')
def panel_page():
    models=_q("SELECT * FROM model_metrics ORDER BY test_rmse")
    pos=sum(1 for m in models if m.get('improvement_pct') and m['improvement_pct']>0)
    confirmed=pos>=len(models)*0.7
    pan=[m for m in models if m.get('panel_rmse')]
    best=min(pan,key=lambda x:x['panel_rmse']) if pan else {}
    return render_template('panel.html',models=models,confirmed=confirmed,
        best_panel=best.get('model_name','—'),best_panel_rmse=best.get('panel_rmse',0),
        best_panel_r2=best.get('panel_r2',0),active='panel')

@app.route('/scenarios')
def scenarios_page():
    labels={'A':'Базовый (2 блока ВВЭР-1200)','B':'Зелёный (4 блока)','C':'Консервативный (1 блок)'}
    KEY={2025,2030,2035,2038,2040,2043,2045,2048,2050,2055,2060}
    scenarios={}
    for sc in ['A','B','C']:
        rows=_q("SELECT * FROM scenarios WHERE scenario_id=? ORDER BY year",sc)
        scenarios[sc]=[r for r in rows if r['year'] in KEY]
    return render_template('scenarios.html',scenarios=scenarios,labels=labels,active='scenarios')

@app.route('/reduction')
def reduction_page():
    rows=_q("SELECT * FROM reduction_summary ORDER BY n_blocks")
    two=next((r for r in rows if r['n_blocks']==2),rows[0])
    return render_template('reduction.html',rows=rows,two_blocks=two,active='reduction')

@app.route('/custom',methods=['GET','POST'])
def custom_calc():
    result=None; form={}
    if request.method=='POST':
        try:
            n=int(request.form.get('n_blocks',2))
            sy=int(request.form.get('start_year',2035))
            iv=int(request.form.get('interval',5))
            cr=float(request.form.get('coal_reduction',40))
            form={'n_blocks':n,'start_year':sy,'interval':iv,'coal_reduction':cr}
            result=_custom_calc(n,sy,iv,cr)
        except Exception as e:
            flash(f'Ошибка расчёта: {e}','error')
    return render_template('custom.html',result=result,form=form,active='custom')

@app.route('/radiation')
def radiation_page():
    avg=_q1("SELECT AVG(radiation_usv) as avg FROM radiation_monitoring")
    avg_bg=avg['avg'] if avg else 0.1258
    monthly=[]
    for year in range(2020,2025):
        for month in range(1,13):
            u=_q1("SELECT radiation_usv FROM radiation_monitoring WHERE year=? AND month=? AND station='Улькен'",year,month)
            b=_q1("SELECT radiation_usv FROM radiation_monitoring WHERE year=? AND month=? AND station='Балхаш'",year,month)
            k=_q1("SELECT radiation_usv FROM radiation_monitoring WHERE year=? AND month=? AND station='Конаев'",year,month)
            monthly.append({'year':year,'month':month,
                'ulken':round(u['radiation_usv'],4) if u else '—',
                'balkhash':round(b['radiation_usv'],4) if b else '—',
                'konaev':round(k['radiation_usv'],4) if k else '—'})
    return render_template('radiation.html',avg_bg=avg_bg,monthly=monthly,active='radiation')

@app.route('/dose')
def dose_page():
    doses=_q("SELECT distance_km,dose_msv_year FROM dose_profiles WHERE profile_type='normal_operation' ORDER BY distance_km")
    return render_template('dose.html',doses=doses,active='dose')

@app.route('/retrain')
def retrain():
    try:
        from ml.train import train_all; train_all()
        from charts import gen_all; gen_all()
        flash('Модели переобучены, графики обновлены.', 'success')
    except Exception as e:
        flash(f'Ошибка: {e}', 'error')
    return redirect(url_for('models_page'))

@app.route('/api/kpi')
def api_kpi(): return jsonify(_q("SELECT * FROM kpi"))

@app.route('/api/history')
def api_history(): return jsonify(_q("SELECT * FROM kz_historical ORDER BY year"))

@app.route('/api/models')
def api_models():
    s = request.args.get('sort', 'test_rmse')
    if s not in {'test_rmse', 'test_r2', 'panel_rmse', 'dm_pval_vs_naive'}: 
        s = 'test_rmse'
    return jsonify(_q(f"SELECT * FROM model_metrics ORDER BY {s}"))

@app.route('/api/predictions')
def api_predictions():
    return jsonify(_q("SELECT * FROM predictions WHERE mode=? ORDER BY model_name,year",
                      request.args.get('mode','kz_only')))

@app.route('/api/scenarios')
def api_scenarios():
    sc=request.args.get('sc','B')
    y0=int(request.args.get('from',2025)); y1=int(request.args.get('to',2060))
    return jsonify(_q("SELECT * FROM scenarios WHERE scenario_id=? AND year>=? AND year<=? ORDER BY year",sc,y0,y1))

@app.route('/api/reduction')
def api_reduction(): return jsonify(_q("SELECT * FROM reduction_summary ORDER BY n_blocks"))

@app.route('/api/reduction/<int:n>')
def api_reduction_n(n):
    r=_q1("SELECT * FROM reduction_summary WHERE n_blocks=?",n)
    return jsonify(r) if r else (jsonify({'error':'not found'}),404)

@app.route('/api/custom',methods=['POST'])
def api_custom():
    d=request.get_json() or {}
    try: return jsonify(_custom_calc(int(d.get('n_blocks',2)),int(d.get('start_year',2035)),int(d.get('interval',5)),float(d.get('coal_reduction',40))))
    except Exception as e: return jsonify({'error':str(e)}),400

@app.route('/api/radiation')
def api_radiation():
    return jsonify(_q("SELECT year,month,radiation_usv,station FROM radiation_monitoring WHERE station=? ORDER BY year,month",
                      request.args.get('station','Улькен')))

@app.route('/api/dose')
def api_dose(): return jsonify(_q("SELECT * FROM dose_profiles ORDER BY profile_type,distance_km"))

@app.route('/api/status')
def api_status():
    c=conn()
    counts={t:c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            for t in ['kz_historical','model_metrics','predictions','scenarios','radiation_monitoring','reduction_summary']}
    c.close()
    return jsonify({'status':'ok','tables':counts})


@app.route('/ml_scenarios')
def ml_scenarios_page():
    labels = {
        'A': 'Базовый (2 блока ВВЭР-1200)',
        'B': 'Зелёный (4 блока ВВЭР-1200)',
        'C': 'Консервативный (1 блок)',
    }
    KEY = {2025,2030,2035,2036,2038,2040,2043,2045,2048,2050,2055,2060}
    scenarios = {}
    for sc in ['A','B','C']:
        rows = _q(
            "SELECT year, nuclear_cap_gw, nuclear_pct, npp_twh, coal_twh, gas_twh, "
            "total_twh, co2_mt as co2_total_ml, co2_phys as co2_energy_phys, "
            "grid_intensity, reduction_pct as red_total "
            "FROM ml_scenarios WHERE scenario_id=? ORDER BY year", sc)
        scenarios[sc] = [r for r in rows if r['year'] in KEY]
    return render_template('ml_scenarios.html', scenarios=scenarios,
                           labels=labels, active='ml_scenarios')

@app.route('/api/ml_scenarios')
def api_ml_scenarios():
    sc = request.args.get('sc', 'B')
    return jsonify(_q("SELECT * FROM ml_scenarios WHERE scenario_id=? ORDER BY year", sc))

if __name__=='__main__':
    app.run(debug=True,host='0.0.0.0',port=5000)
