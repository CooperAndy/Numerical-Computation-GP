"""Official B/E q=4096 -> 8192 evaluation at fixed R=2048.

Only imports hash-verified external member source. Does not densify delivered polylines
or invoke D's prototype implementations. Existing official result files are read-only.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib
import importlib.util
import json
import sys
import time
from pathlib import Path
import numpy as np
import pandas as pd
from _bootstrap import ROOT, SRC
import environment as ENV
from data_loader import Dataset
from integration import PredictionRecord
from pipeline import evaluate_reconstruction
from sample_selection import complexity_metrics, select_representative_samples

METHODS = ('B_Periodic_Cubic_Spline', 'E_Periodic_Linear')
MS = (16, 64, 256)
BASE_Q, FINE_Q, FIXED_R = 4096, 8192, 2048
BASELINE_COORD_ATOL_PX = 1e-10  # identity cross-check only; never changes metric tolerances


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def validate_config(config, dataset):
    ids = config['sample_ids']
    if len(ids) != 3 or len(set(ids)) != 3 or not set(ids).issubset(dataset.by_id):
        raise ValueError('q-doubling requires exactly 3 distinct authoritative sample IDs')
    if config['m_values'] != list(MS) or (config['baseline_q'], config['refinement_q'], config['R']) != (BASE_Q, FINE_Q, FIXED_R):
        raise ValueError('Official q configuration is fixed: m=16,64,256; q=4096/8192; R=2048')
    if not config.get('selection_rule') or not config.get('configuration_origin'):
        raise ValueError('Configuration must declare selection_rule and configuration_origin')


def verify_external_source(root, member, lock):
    """Accept archive bytes or explicitly reviewed, exact-hash source variants."""
    root = Path(root).resolve()
    expected = lock[member]
    hashes = {}
    differences = []
    for relative, digest in expected['files'].items():
        file = root / relative
        if not file.is_file():
            raise ValueError(f'{member} source version mismatch or missing file: {file}')
        actual = sha(file)
        if actual != digest:
            reason = expected.get('compatible_files', {}).get(relative, {}).get(actual)
            if not reason:
                raise ValueError(f'{member} source version mismatch or missing file: {file}')
            differences.append(dict(file=relative, archive_sha256=digest,
                                    actual_sha256=actual, reason=reason))
        hashes[relative] = actual
    return dict(root=str(root), archive=expected['archive'], archive_sha256=expected['archive_sha256'],
                files=hashes, matches_archive_source=not differences,
                approved_source_differences=differences)


def load_external_package(root, member):
    """Distinct package namespace per source path prevents collisions with D's src."""
    root = Path(root).resolve()
    name = '_d_official_q_' + member.lower() + '_' + hashlib.sha256(str(root).encode()).hexdigest()[:16]
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, root/'src/__init__.py', submodule_search_locations=[str(root/'src')])
        if spec is None or spec.loader is None:
            raise ImportError(f'Cannot load member {member} at {root}')
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return importlib.import_module(name + ('.periodic_spline' if member == 'B' else '.baseline'))


def regenerate(sample, m, q, method, b_api, e_api):
    """Match B's reconstruct_for_d / E's official_predictions normalization and query grid."""
    xy, t = sample.nodes(m)
    center = np.array([sample.transform['x_c'], sample.transform['y_c']], dtype=np.float64)
    normalized = (xy - center) / sample.D
    if method == METHODS[0]:
        fit = b_api.fit_periodic_spline(t, normalized)
        curve = fit.evaluate(np.arange(q, dtype=np.float64) / float(q))
    elif method == METHODS[1]:
        curve = e_api.reconstruct_periodic_linear(normalized, t, q)
    else:
        raise ValueError('Only official B/E methods are accepted')
    curve = np.asarray(curve, dtype=np.float64) * sample.D + center
    if curve.shape != (q, 2) or not np.isfinite(curve).all() or np.array_equal(curve[0], curve[-1]):
        raise ValueError('Invalid freshly evaluated official output')
    return curve


def baseline_identity(baseline, delivered):
    if baseline.shape != delivered.shape or delivered.dtype != np.dtype('float64'):
        raise ValueError('Official baseline shape or dtype mismatch')
    difference = np.abs(baseline - delivered)
    maximum = float(difference.max())
    if not np.isfinite(maximum) or maximum > BASELINE_COORD_ATOL_PX:
        raise ValueError(f'Regenerated q=4096 does not match official predictions: max component delta {maximum} px')
    same = baseline.tobytes() == delivered.tobytes()
    return dict(baseline_bitwise_identical=same, baseline_max_coordinate_difference_px=maximum,
                baseline_max_point_difference_px=float(np.linalg.norm(baseline-delivered,axis=1).max()),
                baseline_identity_atol_px=BASELINE_COORD_ATOL_PX,
                baseline_identity_explanation='Coordinates bitwise identical to official input' if same else
                'Within 1e-10 px cross-check tolerance: floating-point arithmetic/normalization roundoff; actual differences recorded. This tolerance does not change stability acceptance thresholds.')


def stability_result(baseline, refinement):
    d0, d1, i0, i1 = (baseline.get('distance_normalized'), refinement.get('distance_normalized'), baseline.get('iou'), refinement.get('iou'))
    computable = all(v is not None and np.isfinite(v) for v in (d0,d1,i0,i1))
    if not computable:
        return dict(delta_distance_normalized_abs=None, delta_iou_abs=None, tolerance_distance=None,
                    tolerance_iou=0.001, distance_pass=False, iou_pass=False, passed=False, result='FAIL', reason='Missing/nonfinite metric')
    dd, di = abs(d1-d0), abs(i1-i0)
    td = max(1e-4, 0.02*abs(d0))
    return dict(delta_distance_normalized_abs=dd, delta_iou_abs=di, tolerance_distance=td,
                tolerance_iou=0.001, distance_pass=bool(dd<=td), iou_pass=bool(di<=0.001),
                passed=bool(dd<=td and di<=0.001), result='PASS' if dd<=td and di<=0.001 else 'FAIL', reason='')


def verify_reference(dataset):
    """Use the included authoritative fleet; check completeness rather than a development audit tree."""
    if len(dataset) != 20 or dataset.errors or dataset.root.parent.name != 'A_Delivery_updated':
        raise ValueError('Require the authoritative 20-vehicle A_Delivery_updated/reference_v2 dataset')
    return sum(1 for file in dataset.root.rglob('*') if file.is_file())


def verify_environment():
    # Actual packages are recorded; exact requirements.txt was installed for the submitted run.
    return ENV.collect()


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--b-root',type=Path,required=True,help='Extracted B_Delivery_to_D_updated algorithm root')
    parser.add_argument('--e-root',type=Path,required=True,help='Extracted Part_E/E_module algorithm root')
    parser.add_argument('--reference-root',type=Path)
    parser.add_argument('--config',type=Path,default=ROOT/'configs/official_q_stability.json')
    parser.add_argument('--out-dir',type=Path,default=ROOT/'results/stability')
    args=parser.parse_args(argv);start=time.perf_counter()
    env=verify_environment();ds=Dataset(args.reference_root);reference_count=verify_reference(ds)
    config=json.loads(args.config.read_text(encoding='utf-8'));validate_config(config,ds)
    lock_file=ROOT/'configs/official_q_sources.lock.json';lock=json.loads(lock_file.read_text(encoding='utf-8'))
    sources={member:verify_external_source(root,member,lock) for member,root in [('B',args.b_root),('E',args.e_root)]}
    b_api=load_external_package(args.b_root,'B');e_api=load_external_package(args.e_root,'E')
    out=args.out_dir.resolve()
    if out.is_relative_to((ROOT/'results/official').resolve()):
        raise ValueError('q experiment may not write into frozen official results')
    out.mkdir(parents=True,exist_ok=True)
    scores=[]
    for sample in ds.samples:
        cm=complexity_metrics(sample)
        scores.append(dict(sample_id=sample.sample_id,score=cm['corner_density_per_100px']+cm['lower_region_corners']+.5*cm['concave_turn_sum_deg'],**cm))
    scores.sort(key=lambda row:(-row['score'],row['sample_id']))
    selected_default=[s.sample_id for s in select_representative_samples(ds.samples,3)]
    provenance=dict(config=config,config_sha256=sha(args.config),config_path=str(args.config.resolve()),
        default_complexity_top3=selected_default,selection_matches_default=config['sample_ids']==selected_default,
        fleet_complexity_ranking=scores,source_lock_sha256=sha(lock_file),external_sources=sources,
        environment=env,reference_root=str(ds.root),authoritative_reference_files_verified=reference_count,
        external_runtime_dependencies='B: original dense partial-pivot LU + periodic_spline; E: original PeriodicLinear; NumPy. D locked runtime supplies metrics/reliability. Full B/E source remains external, not D authorship.',
        q4096_and_q8192='Both grids evaluated by original fit/evaluate APIs on A nodes, no densification and no SciPy substitution')
    write_json(out/'official_q_doubling_provenance.json',provenance)
    raw_roots={m:ROOT/'results/official'/m for m in METHODS}
    official={m:pd.read_csv(root/'official_raw.csv').set_index(['sample_id','m']) for m,root in raw_roots.items()}
    rows=[]
    for sid in config['sample_ids']:
        sample=ds[sid]
        for m in MS:
            for method in METHODS:
                curve0=regenerate(sample,m,BASE_Q,method,b_api,e_api)
                curve1=regenerate(sample,m,FINE_Q,method,b_api,e_api)
                filename=f'{sid}_m{m}.npy' if method==METHODS[0] else f'{sid}__{method}__m{m}.npy'
                delivered=np.load(raw_roots[method]/'predictions'/filename,allow_pickle=False)
                identity=baseline_identity(curve0,delivered)
                row=dict(sample_id=sid,method=method,m=m,baseline_q=BASE_Q,refinement_q=FINE_Q,R=FIXED_R,**identity)
                for tag,curve,q in [('baseline',curve0,BASE_Q),('refinement',curve1,FINE_Q)]:
                    record=PredictionRecord(sid,method,m,curve,q,'pixel','ok',notes='Original member algorithm re-evaluated for official q stability; not an additional competing method')
                    metric=evaluate_reconstruction(sample,curve,method=method,m=m,q=q,R=FIXED_R,coordinate_system='pixel')
                    for field in ('distance_px','distance_normalized','iou','validity_status','metrics_status','self_intersection','out_of_bounds','failure_reason','reliability_warning'):
                        row[f'{tag}_{field}']=metric.get(field)
                    row[f'{tag}_warnings']=json.dumps(metric.get('warnings',[]),ensure_ascii=False)
                    row[f'{tag}_reliability_json']=json.dumps({k:v for k,v in metric.items() if k.startswith('val_')},default=lambda v:v.item() if isinstance(v,np.generic) else str(v),allow_nan=False)
                    if tag=='baseline':base_metric=metric
                    else:fine_metric=metric
                stored=official[method].loc[(sid,m)]
                row['baseline_vs_published_distance_difference_abs']=abs(base_metric['distance_normalized']-stored.distance_normalized)
                row['baseline_vs_published_iou_difference_abs']=abs(base_metric['iou']-stored.iou)
                row['baseline_vs_refinement_even_indices_identical']=bool(np.array_equal(curve0,curve1[::2]))
                row.update(stability_result(base_metric,fine_metric));rows.append(row)
                print(f'[official q] {len(rows)}/18 {sid} m={m} {method}: {row["result"]}, delta IoU={row["delta_iou_abs"]:.9g}',flush=True)
    if len(rows)!=18 or len({(r['sample_id'],r['method'],r['m']) for r in rows})!=18:
        raise ValueError('Incomplete official q experiment')
    for member,root in [('B',args.b_root),('E',args.e_root)]:verify_external_source(root,member,lock)
    verify_reference(ds)
    pd.DataFrame(rows).to_csv(out/'official_q_doubling.csv',index=False)
    summary=dict(n_vehicles=3,n_densities=3,n_methods=2,n_paired_checks=18,baseline_q=BASE_Q,refinement_q=FINE_Q,R=FIXED_R,
      n_pass=sum(r['passed'] for r in rows),n_fail=sum(not r['passed'] for r in rows),sample_ids=config['sample_ids'],
      max_delta_distance_normalized_abs=max(r['delta_distance_normalized_abs'] for r in rows if r['delta_distance_normalized_abs'] is not None),
      max_delta_iou_abs=max(r['delta_iou_abs'] for r in rows if r['delta_iou_abs'] is not None),
      baseline_bitwise_identical_count=sum(r['baseline_bitwise_identical'] for r in rows),
      max_baseline_coordinate_difference_px=max(r['baseline_max_coordinate_difference_px'] for r in rows),
      wall_time_s=time.perf_counter()-start,
      thresholds=dict(normalized_distance='max(1e-4, 0.02 * baseline)',iou=0.001),
      teammate_reference_note='Teammate claimed 18/18 and approx 0.000506 IoU change; not used as input or as a pass criterion.',
      environment=env,provenance_file='official_q_doubling_provenance.json',csv_sha256=sha(out/'official_q_doubling.csv'))
    write_json(out/'official_q_doubling_summary.json',summary)
    if out == (ROOT/'results/stability').resolve():
        from official_stability import render_stability_report
        render_stability_report()
    print(json.dumps(summary,indent=2),flush=True)
    return int(summary['n_fail']>0)


if __name__=='__main__':
    raise SystemExit(main())
