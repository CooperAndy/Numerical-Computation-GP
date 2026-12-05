"""Scientific integration checks retained for the academic submission."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from data_loader import Dataset, normalize, denormalize
from rasterization import rasterize_curve
from final_workflow import METHODS, load_records, paired_statistics
from investigate_tracing_artefacts import load_official_curves
from official_q_stability import stability_result, baseline_identity, validate_config

ROOT=Path(__file__).resolve().parents[1]


def test_authoritative_20_vehicles_and_all_sampling_nodes(dataset):
    assert len(dataset)==20 and not dataset.errors
    assert dataset.root == (ROOT/'data/reference/A_Delivery_updated/reference_v2').resolve()
    for sample in dataset:
        assert np.array_equal(rasterize_curve(sample.contour,sample.image_shape),sample.mask_ext)
        assert np.allclose(denormalize(normalize(sample.contour,sample.transform),sample.transform),sample.contour,rtol=0,atol=1e-12)
        for m in (16,32,64,128,256):
            xy,t=sample.nodes(m)
            assert xy.shape==(m,2) and np.array_equal(t,np.arange(m)/m)


@pytest.mark.parametrize('method',METHODS)
def test_official_input_grid_and_coordinates_are_unchanged(dataset,method):
    folder=ROOT/'results/official'/method/'predictions'
    records=load_records(method,folder,dataset)
    assert len(records)==100 and len({(r.sample_id,r.m) for r in records})==100
    for r in records:
        filename=f'{r.sample_id}_m{r.m}.npy' if method==METHODS[0] else f'{r.sample_id}__{method}__m{r.m}.npy'
        original=np.load(folder/filename,allow_pickle=False)
        assert r.curve_xy.tobytes()==original.tobytes()
        assert r.q==4096 and r.coordinate_system=='pixel'


def test_tracing_uses_100_official_curves_and_both_crossings(dataset):
    from curve_validation import self_intersection_info
    curves,source=load_official_curves(dataset)
    assert len(curves)==100 and source==ROOT/'results/official/B_Periodic_Cubic_Spline/predictions'
    cases={(sid,m) for (sid,m),c in curves.items() if self_intersection_info(c)['n_crossings']>0}
    assert cases=={('tud_354072-sml',32),('tud_354072-sml',256)}


@pytest.mark.parametrize('fault',['missing','duplicate'])
def test_tracing_rejects_incomplete_or_duplicate_grid(dataset,monkeypatch,fault):
    import investigate_tracing_artefacts as tracing
    records=load_records(METHODS[0],ROOT/'results/official'/METHODS[0]/'predictions',dataset)
    records=records[:-1] if fault=='missing' else records[:-1]+records[:1]
    monkeypatch.setattr(tracing.b_adapter,'load_b_predictions',lambda *a,**k:records)
    with pytest.raises(ValueError,match='100 unique'):tracing.load_official_curves(dataset)


def test_paired_statistics_has_20_independent_vehicles():
    df=pd.read_csv(ROOT/'results/official/comparison/comparison_raw.csv')
    result=paired_statistics(df)
    assert len(df)==200 and set(result.n_complete_vehicle_pairs)=={20}
    assert result.set_index('metric').loc['distance_normalized','n_B_better']==19
    assert result.set_index('metric').loc['iou','n_B_better']==18


@pytest.mark.parametrize('dd,di,passed',[(1e-4,.001,True),(1.00001e-4,0,False),(0,.0010001,False)])
def test_original_stability_thresholds(dd,di,passed):
    result=stability_result({'distance_normalized':0.,'iou':0.},{'distance_normalized':dd,'iou':di})
    assert result['passed']==passed and result['tolerance_distance']==1e-4 and result['tolerance_iou']==.001


def test_q_experiment_design_and_baseline_identity(dataset):
    config=json.loads((ROOT/'configs/official_q_stability.json').read_text())
    validate_config(config,dataset)
    a=np.zeros((4,2),dtype=np.float64)
    assert baseline_identity(a,a)['baseline_bitwise_identical']
    with pytest.raises(ValueError):baseline_identity(a,a+1e-4)
    with pytest.raises(ValueError):validate_config({**config,'R':4096},dataset)


def test_archived_official_stability_results_are_complete():
    q=pd.read_csv(ROOT/'results/stability/official_q_doubling.csv')
    r=pd.read_csv(ROOT/'results/stability/official_R_doubling.csv')
    assert len(q)==18 and len(r)==200
    assert q.passed.all() and r.passed.all() and q.baseline_bitwise_identical.all()
    assert set(q.baseline_q)=={4096} and set(q.refinement_q)=={8192} and set(q.R)=={2048}
    assert q.delta_iou_abs.max()==pytest.approx(.0007497385036272508)
