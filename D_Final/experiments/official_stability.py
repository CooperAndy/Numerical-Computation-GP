"""Official delivered-curve metric stability: hold q=4096 fixed and double R."""
import argparse,time,json
import pandas as pd
from _bootstrap import ROOT
from final_workflow import METHODS,load_records,dump
from data_loader import Dataset

def stability_main(argv=None):
    ap=argparse.ArgumentParser();ap.add_argument('--reference-root');args=ap.parse_args(argv)
    ds=Dataset(args.reference_root);rows=[];t=time.perf_counter()
    for method in METHODS:
        baseline=pd.read_csv(ROOT/'results/official'/method/'official_raw.csv',keep_default_na=False,na_values=['']).set_index(['sample_id','m'])
        records=load_records(method,ROOT/'results/official'/method/'predictions',ds)
        for i,r in enumerate(records):
            b=baseline.loc[(r.sample_id,r.m)];v=r.evaluate(ds,R=4096)
            if pd.isna(b.distance_normalized) or v['distance_normalized'] is None:
                rows.append(dict(sample_id=r.sample_id,method=method,m=r.m,tested=False,passed=False,reason='NA geometry'))
                continue
            delta=abs(v['distance_normalized']-b.distance_normalized);di=abs(v['iou']-b.iou);tol=max(1e-4,.02*abs(b.distance_normalized))
            rows.append(dict(sample_id=r.sample_id,method=method,m=r.m,q=4096,baseline_R=2048,variant_R=4096,
                baseline_distance=b.distance_normalized,variant_distance=v['distance_normalized'],delta_distance_abs=delta,tolerance_distance=tol,
                delta_iou_abs=di,tolerance_iou=1e-3,tested=True,passed=bool(delta<=tol and di<=1e-3)))
            if (i+1)%20==0:print(f'[stability] {method}: {i+1}/100',flush=True)
    df=pd.DataFrame(rows);out=ROOT/'results/stability';out.mkdir(parents=True,exist_ok=True);df.to_csv(out/'official_R_doubling.csv',index=False)
    summary=dict(n_settings=len(df),n_vehicles=20,n_pass=int(df.passed.sum()),n_fail=int((~df.passed).sum()),wall_time_s=time.perf_counter()-t,
        experiment='Official R-doubling: q=4096 fixed; R=2048 -> 4096',
        q_stability_report='Separate 18-pair original-algorithm experiment: official_q_doubling_summary.json')
    dump(out/'stability_summary.json',summary)
    render_stability_report()
    print(summary,flush=True);return int(summary['n_fail']>0)


def render_stability_report():
    """Combine independently executed official R and q evidence without mixing prototypes."""
    folder=ROOT/'results/stability'
    r_path=folder/'stability_summary.json';q_path=folder/'official_q_doubling_summary.json'
    lines=['# Official numerical stability — D academic submission', '',
           'Original thresholds remain unchanged: |delta normalized distance| <= max(1e-4, 2% of baseline); |delta IoU| <= 0.001.', '',
           '## Official R-doubling — 200 settings', '']
    if r_path.exists():
        r=json.loads(r_path.read_text(encoding='utf-8'))
        lines += [f'20 vehicles x 5 densities x 2 methods; q=4096 fixed, R=2048 -> 4096. Passed {r["n_pass"]}/{r["n_settings"]}, failed {r["n_fail"]}.',
                  'Evidence: results/stability/official_R_doubling.csv; stability_summary.json.']
    else:lines += ['Not yet executed in this package.']
    lines += ['', '## Official q-doubling — 18 paired checks', '']
    if q_path.exists():
        q=json.loads(q_path.read_text(encoding='utf-8'))
        lines += [f'3 vehicles x 3 densities (m=16,64,256) x 2 original algorithms; q=4096 -> 8192, R=2048 fixed. Passed {q["n_pass"]}/{q["n_paired_checks"]}; failed {q["n_fail"]}.',
                  f'Max absolute normalized-distance change: {q["max_delta_distance_normalized_abs"]:.12g}; max absolute IoU change: {q["max_delta_iou_abs"]:.12g}.',
                  f'Regenerated q=4096 baseline: {q["baseline_bitwise_identical_count"]}/18 arrays bitwise identical; maximum coordinate difference {q["max_baseline_coordinate_difference_px"]:.12g} px.',
                  'The unchanged original B/E APIs are loaded from explicitly supplied, hash-verified external source directories. Both grids are evaluated from authoritative A sampling nodes; no polyline densification or SciPy substitution.',
                  'Full CSV includes both metric/reliability outcomes, absolute deltas, tolerances and PASS/FAIL; source fingerprints, ranking and configuration provenance are in official_q_doubling_provenance.json.']
    else:lines += ['Run experiments/official_q_stability.py with --b-root and --e-root to generate this separate evidence.']
    lines += ['', '## Historical prototypes', '',
              'Historical prototype experiments are retained in the separate D_Final development version, not duplicated in this submission and not used as official evidence.', '',
              'Selection: the documented D complexity ranking on the authoritative 20-vehicle fleet chooses tud_29060-sml, tud_354002-sml, tud_29045-sml. The supplied archives contained no separate teammate official q-stability configuration; this is an independent rerun of the existing D 18-cell layout. External algorithms remain B/E authorship.', '',
              'Only these 18 vehicle-density-method cells are covered by official q-doubling; the result is not an all-200 q-doubling claim. Pixel raster quantization and reference tracing artefacts remain limitations.']
    (ROOT/'reports/numerical_stability_report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
