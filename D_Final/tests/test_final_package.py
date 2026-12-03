"""Final integration regressions: strict inputs, paired units, packaging and unchanged math."""
from pathlib import Path
from types import SimpleNamespace
import hashlib,json,shutil
import numpy as np
import pandas as pd
import pytest
from adapters import b_adapter as B,e_adapter as E
import paths
from final_workflow import METHODS,MS,load_records,validate_comparison_frame,paired_statistics
from final_figures import mean_sd

ROOT=Path(__file__).resolve().parents[1]

@pytest.mark.parametrize('name',['metrics.py','curve_validation.py','rasterization.py','pipeline.py','data_loader.py','integration.py','qa.py'])
def test_original_math_and_threshold_modules_byte_unchanged(name):
    assert (ROOT/'src'/name).read_bytes()==(ROOT/'archive/original_D_source/src'/name).read_bytes()

def test_packaged_reference_takes_priority_over_parent(monkeypatch):
    monkeypatch.delenv('D_REFERENCE_ROOT',raising=False)
    assert paths.find_reference_root()==(ROOT/'data/reference/A_Delivery_updated/reference_v2').resolve()

@pytest.mark.parametrize('method',METHODS)
def test_full_official_input_grid_and_float64_identity(dataset,method):
    folder=ROOT/'results/official'/method/'predictions';before={f.name:hashlib.sha256(f.read_bytes()).digest() for f in folder.iterdir()}
    records=load_records(method,folder,dataset)
    assert len(records)==100
    for r in records:
        filename=f'{r.sample_id}_m{r.m}.npy' if method==METHODS[0] else f'{r.sample_id}__{method}__m{r.m}.npy'
        assert r.curve_xy.tobytes()==np.load(folder/filename,allow_pickle=False).tobytes()
    assert before=={f.name:hashlib.sha256(f.read_bytes()).digest() for f in folder.iterdir()}

def copy_e(tmp_path):
    src=next((ROOT/'results/official/E_Periodic_Linear/predictions').glob('*.npy'))
    shutil.copy2(src,tmp_path/src.name);shutil.copy2(src.with_suffix('.json'),tmp_path/src.with_suffix('.json').name)
    return tmp_path/src.name

@pytest.mark.parametrize('field,value',[('q',8192),('dtype','float32'),('shape',[1,2]),('coordinate_system','normalized'),('sample_id','wrong'),('method','B_Periodic_Cubic_Spline'),('m',3),('endpoint_duplicated',True),('status','unknown')])
def test_e_rejects_mismatched_metadata(tmp_path,dataset,field,value):
    f=copy_e(tmp_path);meta=json.loads(f.with_suffix('.json').read_text());meta[field]=value;f.with_suffix('.json').write_text(json.dumps(meta))
    with pytest.raises((ValueError,KeyError)):E.load_predictions(tmp_path,dataset)

@pytest.mark.parametrize('case',['missing_sidecar','orphan_sidecar','missing_dtype','incomplete_grid','float32'])
def test_e_rejects_missing_and_incomplete_inputs(tmp_path,dataset,case):
    f=copy_e(tmp_path)
    if case=='missing_sidecar':f.with_suffix('.json').unlink()
    if case=='orphan_sidecar':f.unlink()
    if case=='missing_dtype':
        meta=json.loads(f.with_suffix('.json').read_text());meta.pop('dtype');f.with_suffix('.json').write_text(json.dumps(meta))
    if case=='float32':np.save(f,np.load(f).astype('float32'))
    with pytest.raises((ValueError,KeyError)):E.load_predictions(tmp_path,dataset)

def test_b_flat_prediction_folder_discovery_and_identity(dataset):
    folder=ROOT/'results/official/B_Periodic_Cubic_Spline/predictions'
    identity=B.verify_bitwise_identity(folder)
    assert identity['n_identical']==identity['n_curves']==100
    inspection=B.inspect_delivery(folder,dataset=dataset)
    assert inspection['complete_grid'] and inspection['n_errors']==0

def test_grid_rejects_duplicate_missing_unknown_method(dataset):
    rs=E.load_predictions(ROOT/'results/official/E_Periodic_Linear/predictions',dataset)
    for bad in [rs[:-1],rs+[rs[0]]]:
        with pytest.raises(ValueError):E.validate_grid(bad,dataset,METHODS[1])

def synthetic_frame():
    return pd.DataFrame([dict(sample_id=f'v{i}',method=method,m=m,q=4096,R=2048,
      distance_normalized=float(i+1)+(0.1 if method==METHODS[0] else .2),distance_px=1.,
      iou=.9+(.01 if method==METHODS[0] else 0),validity_status='valid',metrics_status='ok',evaluated_in='pixel')
      for i in range(20) for m in MS for method in METHODS])

@pytest.mark.parametrize('change',['duplicate','missing','q','R','method','coordinate','NA'])
def test_comparison_rejects_bad_rows(change):
    df=synthetic_frame();df=df[df.method==METHODS[0]].copy();expected=set(zip(df.sample_id,df.m))
    if change=='duplicate':df=pd.concat([df,df.iloc[:1]])
    elif change=='missing':df=df.iloc[1:]
    elif change=='q':df.iloc[0,df.columns.get_loc('q')]=8192
    elif change=='R':df.iloc[0,df.columns.get_loc('R')]=4096
    elif change=='method':df.iloc[0,df.columns.get_loc('method')]='prototype'
    elif change=='coordinate':df.iloc[0,df.columns.get_loc('evaluated_in')]='normalized'
    elif change=='NA':df.iloc[0,df.columns.get_loc('iou')]=np.nan
    with pytest.raises(ValueError):validate_comparison_frame(df,METHODS[0],expected)

def test_paired_statistics_uses_20_vehicles_and_five_densities():
    result=paired_statistics(synthetic_frame())
    assert list(result.n_complete_vehicle_pairs)==[20,20]
    assert result.iloc[0].mean_B_minus_E==pytest.approx(-.1)
    assert result.iloc[1].mean_B_minus_E==pytest.approx(.01)
    assert list(result.n_B_better)==[20,20]

def test_incomplete_vehicle_is_not_averaged_over_fewer_densities():
    df=synthetic_frame();df.loc[0,'distance_normalized']=np.nan;df.loc[0,'metrics_status']='NA'
    result=paired_statistics(df).set_index('metric')
    assert result.loc['distance_normalized','n_complete_vehicle_pairs']==19
    assert result.loc['distance_normalized','n_incomplete_vehicle_pairs']==1
    assert result.loc['iou','n_complete_vehicle_pairs']==20

def test_final_plot_aggregates_sd_over_vehicles():
    df=synthetic_frame();g=mean_sd(df,'distance_normalized')
    assert set(g['count'])=={20}
    assert g.iloc[0]['std']==pytest.approx(np.std(np.arange(1,21),ddof=1))

def test_qa_report_does_not_hide_arclength_warnings(dataset):
    import run_dataset_qa as Q
    from qa import run_qa
    res=run_qa(verbose=False);report=Q.markdown_report(res['summary'],res['rows'])
    assert 'no tolerance was relaxed' in report and 'WARN' in report

def test_official_cli_entrypoints_route_to_final_workflow():
    for name,needle in [('run_official_evaluation.py','evaluate_main'),('run_method_comparison.py','compare_main'),('run_stability_check.py','stability_main')]:
        assert f'raise SystemExit({needle}())' in (ROOT/'experiments'/name).read_text()


def test_flagged_figure_uses_every_actual_warned_density():
    from final_figures import flagged_settings
    df = synthetic_frame()
    df.loc[(df.sample_id == 'v0') & (df.m == 32), 'validity_status'] = 'valid_with_warnings'
    df.loc[(df.sample_id == 'v1') & (df.m == 128), 'validity_status'] = 'invalid'
    assert set(flagged_settings(df)) == {('v0',32),('v1',128)}
