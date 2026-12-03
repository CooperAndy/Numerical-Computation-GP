"""Final package orchestration. D metrics and validation are imported unchanged."""
from pathlib import Path
import argparse, hashlib, json, sys, time
import numpy as np
import pandas as pd
from scipy import stats
from _bootstrap import ROOT, SRC
sys.path.insert(0, str(SRC))
from adapters import b_adapter as B, e_adapter as E
from data_loader import Dataset
from integration import PredictionRecord
import environment as ENV
from run_official_evaluation import clean_row, cross_validate_against_prototype
from run_vehicle_evaluation import summarise

METHODS = ('B_Periodic_Cubic_Spline', 'E_Periodic_Linear')
MS = (16,32,64,128,256)

def dump(path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2,default=str,allow_nan=False)+'\n',encoding='utf-8')

def file_hashes(root):
    return {f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(Path(root).glob('*')) if f.is_file()}

def load_records(method, source, ds):
    if method == METHODS[1]: return E.load_predictions(source,ds)
    if method != METHODS[0]: raise ValueError('Only official B and E accepted')
    root=Path(source)
    arrays=sorted(root.glob('*.npy')); sides=sorted(root.glob('*.json'))
    if {p.stem for p in arrays}!={p.stem for p in sides}:raise ValueError('B unpaired files')
    for f in arrays:
        meta=json.loads(f.with_suffix('.json').read_text(encoding='utf-8'))
        required=('sample_id','m','q','shape','dtype','method','coordinate_space','validation','duplicate_endpoint')
        if any(k not in meta for k in required):raise ValueError(f'{f.name}: incomplete B metadata')
        a=np.load(f,allow_pickle=False)
        if a.shape!=(4096,2) or a.dtype!=np.dtype('float64'):raise ValueError('B shape/dtype mismatch')
        if meta['method']!='periodic_cubic_spline':raise ValueError('Wrong B algorithm declaration')
    records=[r for r,rep in B.iter_records(source,dataset=ds)]
    E.validate_grid(records,ds,method)
    return records

def evaluate_main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--source');ap.add_argument('--method-id',choices=METHODS,default=METHODS[0])
    ap.add_argument('--reference-root');ap.add_argument('--R',type=int,default=2048)
    ap.add_argument('--out-dir');ap.add_argument('--no-figures',action='store_true')
    args=ap.parse_args(argv); t=time.perf_counter(); ds=Dataset(args.reference_root)
    if len(ds.by_id)!=20 or ds.errors: raise ValueError('Require all 20 authoritative vehicles')
    out=Path(args.out_dir) if args.out_dir else ROOT/'results/official'/args.method_id
    source=Path(args.source) if args.source else ROOT/'results/official'/args.method_id/'predictions'
    before=file_hashes(source); records=load_records(args.method_id,source,ds)
    rows=[]
    for i,r in enumerate(records):
        rows.append(clean_row(r.evaluate(ds,R=args.R)))
        if (i+1)%20==0:print(f'[official] {args.method_id}: {i+1}/{len(records)}',flush=True)
    df=pd.DataFrame(rows)
    for c in ['distance_normalized','distance_px','iou']:df[c]=pd.to_numeric(df[c],errors='coerce')
    out.mkdir(parents=True,exist_ok=True)
    df.to_csv(out/'official_raw.csv',index=False)
    summary,_=summarise(df)
    # A failed setting is counted once even if it has invalid geometry and NA metrics.
    failures=(df.validity_status.eq('invalid') | df.metrics_status.eq('NA'))
    for idx,row in summary.iterrows():
        mask=df.m.eq(row.m);summary.loc[idx,'n_failures']=int(failures[mask].sum());summary.loc[idx,'failure_rate']=float(failures[mask].mean())
    summary.to_csv(out/'official_summary.csv',index=False)
    df.groupby(['sample_id','method'])[['distance_normalized','distance_px','iou']].mean().reset_index().to_csv(out/'official_per_sample.csv',index=False)
    pd.DataFrame([dict(method=args.method_id,n_settings=len(df),n_vehicles=20,
       mean_distance_normalized=df.distance_normalized.mean(),mean_iou=df.iou.mean(),
       n_invalid=int(df.validity_status.eq('invalid').sum()),n_flagged=int(df.validity_status.ne('valid').sum()),
       n_metrics_na=int(df.metrics_status.eq('NA').sum()),n_failures=int(failures.sum()),failure_rate=float(failures.mean()))]).to_csv(out/'official_summary_overall.csv',index=False)
    flagged=df[df.validity_status!='valid'];flagged.to_csv(out/'official_flagged.csv',index=False)
    cols=[c for c in df if c in ('sample_id','method','m','q','R','validity_status','metrics_status','warnings','failure_reason','self_intersection','out_of_bounds','distance_normalized','iou') or c.startswith('val_')]
    df[cols].to_csv(out/'official_reliability.csv',index=False)
    if args.method_id==METHODS[0]:
        inspection=B.inspect_delivery(source,dataset=ds)
        if inspection['n_errors'] or not inspection['complete_grid']:raise ValueError('B inspection failed')
        dump(out/'b_delivery_inspection.json',inspection)
        cv=cross_validate_against_prototype(records,ds);cv.pop('_frame').to_csv(out/'official_cross_validation_geometry.csv',index=False)
        dump(out/'independent_scipy_cross_validation.json',cv)
    if before!=file_hashes(source):raise RuntimeError('Prediction files changed during evaluation')
    meta=dict(method_id=args.method_id,n_settings=len(df),n_vehicles=20,R=args.R,q_observed=[4096],
        environment=ENV.collect(),source=str(source),reference_root=str(ds.root),
        prediction_sha256=before,coordinate_system='pixel',wall_time_s=time.perf_counter()-t,
        timestamp=time.strftime('%Y-%m-%dT%H:%M:%S%z'),coordinates_unchanged=True,
        ownership='D evaluates delivered predictions; B/E own their algorithms')
    dump(out/'run_metadata.json',meta)
    report=ROOT/'reports'/('official_B_evaluation.md' if args.method_id==METHODS[0] else 'official_E_evaluation.md')
    report.write_text(f'# {args.method_id}: D evaluation\n\n20 vehicles × 5 densities = 100 settings; q=4096, R={args.R}.\n\n'
      f'Mean symmetric contour distance / D = {df.distance_normalized.mean():.9g}; mean IoU = {df.iou.mean():.3f}.\n\n'
      f'Flagged: {len(flagged)}; invalid: {df.validity_status.eq("invalid").sum()}; NA: {df.metrics_status.eq("NA").sum()}. '
      'Warnings remain in all CSVs; computable metrics are retained.\n\nPredictions and JSON sidecars are read unchanged. '
      'Metrics use the original D pipeline and rasterization convention. Per-density SD describes variation across 20 vehicles. '
      'Pooled setting means are descriptive; statistical tests average repeated densities per vehicle.\n',encoding='utf-8')
    print(f'[official] finished {args.method_id} in {meta["wall_time_s"]:.1f}s',flush=True)
    return 0

def validate_comparison_frame(df,method,expected):
    need={'sample_id','method','m','q','R','distance_normalized','distance_px','iou','validity_status','metrics_status'}
    if not need.issubset(df):raise ValueError('Missing evaluation columns')
    if set(df.method)!={method}:raise ValueError('Incorrect method identifier')
    if df.duplicated(['sample_id','m']).any():raise ValueError('Duplicate settings')
    if set(zip(df.sample_id,df.m))!=expected:raise ValueError('Incomplete comparison grid')
    if set(df.q)!={4096} or set(df.R)!={2048}:raise ValueError('q/R mismatch')
    # NA rows are explicit, retained in raw/denominators, and cannot become partial-mean pairs.
    bad=df[['distance_normalized','distance_px','iou']].isna().any(axis=1)
    if (bad & df.metrics_status.ne('NA')).any():raise ValueError('Unmarked missing metrics')
    if 'evaluated_in' in df and set(df.evaluated_in.dropna())!={'pixel'}:raise ValueError('Coordinate mismatch')

def paired_statistics(df):
    rows=[]
    for metric in ('distance_normalized','iou'):
        wide=df.pivot(index=['sample_id','m'],columns='method',values=metric)
        delta=(wide[METHODS[0]]-wide[METHODS[1]]).groupby(level=0).agg(lambda x:x.mean() if x.notna().all() and len(x)==5 else np.nan)
        good=delta.dropna().to_numpy();n=len(good)
        if n<2: raise ValueError('Fewer than two complete vehicle pairs')
        sem=stats.sem(good);ci=stats.t.interval(.95,n-1,loc=good.mean(),scale=sem) if sem>0 else (good.mean(),good.mean())
        w=stats.wilcoxon(good) if np.any(good!=0) else None
        rows.append(dict(metric=metric,n_vehicles_total=20,n_complete_vehicle_pairs=n,n_incomplete_vehicle_pairs=20-n,
          mean_B_minus_E=good.mean(),sd_vehicle_differences=good.std(ddof=1),ci95_low=ci[0],ci95_high=ci[1],
          wilcoxon_stat=float(w.statistic) if w else 0.,wilcoxon_p=float(w.pvalue) if w else 1.,
          n_B_better=int((good<0).sum() if metric=='distance_normalized' else (good>0).sum()),
          unit='vehicle; five repeated densities averaged',ci_method='paired vehicle differences, Student t 95%',
          inference='two metrics tested; p-values unadjusted, descriptive exploratory inference'))
    return pd.DataFrame(rows)

def compare_main(argv=None):
    ap=argparse.ArgumentParser();ap.add_argument('--root');args=ap.parse_args(argv)
    root=Path(args.root) if args.root else ROOT/'results/official';ds=Dataset()
    expected={(sid,m) for sid in ds.by_id for m in MS};frames=[];metas={}
    for method in METHODS:
        df=pd.read_csv(root/method/'official_raw.csv',keep_default_na=False,na_values=[''])
        validate_comparison_frame(df,method,expected);frames.append(df)
        meta=json.loads((root/method/'run_metadata.json').read_text(encoding='utf-8'))
        if meta['R']!=2048 or meta['q_observed']!=[4096]:raise ValueError('Metadata q/R mismatch')
        if Path(meta['reference_root']).resolve()!=ds.root.resolve():raise ValueError('Reference source mismatch')
        metas[method]=meta
    df=pd.concat(frames,ignore_index=True);out=root/'comparison';out.mkdir(exist_ok=True)
    df.to_csv(out/'comparison_raw.csv',index=False)
    summaries=pd.concat([pd.read_csv(root/m/'official_summary.csv') for m in METHODS],ignore_index=True)
    summaries.to_csv(out/'comparison_summary.csv',index=False)
    paired=paired_statistics(df);paired.to_csv(out/'paired_statistics.csv',index=False)
    df.groupby(['sample_id','method'])[['distance_normalized','iou']].mean().reset_index().to_csv(out/'comparison_per_vehicle.csv',index=False)
    dump(out/'comparison_metadata.json',dict(n_vehicles=20,n_densities=5,n_settings=200,q=4096,R=2048,methods=METHODS,
      reference_root=str(ds.root),environment=ENV.collect(),unit_of_analysis='20 vehicles; repeated densities averaged per vehicle',
      n_na=int(df.metrics_status.eq('NA').sum()),n_invalid=int(df.validity_status.eq('invalid').sum()),
      raw_sha256={m:hashlib.sha256((root/m/'official_raw.csv').read_bytes()).hexdigest() for m in METHODS}))
    from final_figures import make_figures
    make_figures(df,ds)
    lines=['# Official B/E comparison','', '20 vehicles × 5 densities × 2 methods = 200 settings. q=4096; R=2048.',
      '', 'The independent paired unit is the vehicle (n=20); all five densities are averaged within each vehicle. SD and confidence intervals refer to vehicle differences. Tests are exploratory; two unadjusted metric p-values are shown.', '',
      '| Metric | Mean B − E | Vehicle SD | 95% CI | Wilcoxon p | B better / 20 |','|---|---:|---:|---|---:|---:|']
    for r in paired.itertuples():lines.append(f'| {r.metric} | {r.mean_B_minus_E:.8g} | {r.sd_vehicle_differences:.8g} | [{r.ci95_low:.8g}, {r.ci95_high:.8g}] | {r.wilcoxon_p:.6g} | {r.n_B_better} |')
    lines+=['','Lower distance and higher IoU indicate better fidelity. Warnings are not exclusions. NA rows remain in raw data and failure denominators; incomplete vehicles are reported and excluded from paired inference rather than averaged over fewer densities.',
      '', 'Contours are pixel staircases; convergence on these data is not evidence for textbook smooth-curve spline order. IoU is quantized by image resolution.']
    (ROOT/'reports/method_comparison_report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    rel=df.groupby('method').agg(n_settings=('m','size'),n_vehicles=('sample_id','nunique'),n_flagged=('validity_status',lambda x:int(x.ne('valid').sum())),n_invalid=('validity_status',lambda x:int(x.eq('invalid').sum())),n_na=('metrics_status',lambda x:int(x.eq('NA').sum())))
    (ROOT/'reports/reliability_analysis.md').write_text('# Reliability analysis\n\n'+rel.to_string()+'\n\nAll original D validation thresholds remain unchanged. Flagged rows remain scored when possible. Inspect each method’s official_reliability.csv and official_flagged.csv.\n',encoding='utf-8')
    print(paired.to_string(index=False));return 0
