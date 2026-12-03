"""Strict read-only adapter for E's official D-format files."""
import json
from pathlib import Path
import numpy as np
from integration import PredictionRecord

METHOD = 'E_Periodic_Linear'

def load_predictions(source, dataset):
    root = Path(source)
    arrays = sorted(root.glob('*.npy'))
    sides = sorted(root.glob('*.json'))
    if {p.stem for p in arrays} != {p.stem for p in sides}:
        raise ValueError('E prediction/sidecar pairing mismatch')
    records = []
    for f in arrays:
        meta = json.loads(f.with_suffix('.json').read_text(encoding='utf-8'))
        for field in ('dtype', 'shape', 'endpoint_duplicated'):
            if field not in meta:
                raise ValueError(f'{f.name}: missing {field}')
        arr = np.load(f, allow_pickle=False)
        if arr.shape != (4096, 2) or arr.dtype != np.dtype('float64'):
            raise ValueError(f'{f.name}: require (4096, 2) float64')
        rec = PredictionRecord.load(f)
        if (rec.method != METHOD or rec.coordinate_system != 'pixel'
                or meta['endpoint_duplicated'] is not False):
            raise ValueError(f'{f.name}: wrong E method/coordinates/endpoint declaration')
        records.append(rec)
    validate_grid(records, dataset, METHOD)
    return records

def validate_grid(records, dataset, method):
    expected = {(sid, m) for sid in dataset.by_id for m in (16,32,64,128,256)}
    actual = [(r.sample_id, r.m) for r in records]
    if len(actual) != len(set(actual)) or set(actual) != expected:
        raise ValueError('Incomplete, duplicate or unexpected prediction settings')
    for r in records:
        if r.method != method or r.q != 4096 or r.coordinate_system != 'pixel':
            raise ValueError('Method, q or coordinate system mismatch')
        if r.curve_xy.dtype != np.dtype('float64'):
            raise ValueError('Official curves must be float64')
