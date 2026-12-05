"""Optional scientific cross-check against the separate full development version."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from _bootstrap import ROOT


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--full-root',type=Path,required=True,help='Unmodified D_Final directory')
    args=parser.parse_args(argv)
    checks=[]
    for file in sorted((ROOT/'results/official').rglob('*.csv')):
        original=args.full_root/file.relative_to(ROOT)
        a=pd.read_csv(original,keep_default_na=False)
        b=pd.read_csv(file,keep_default_na=False)
        if list(a.columns)!=list(b.columns) or a.shape!=b.shape:
            raise ValueError(f'Schema or row count differs: {file}')
        maximum=0.
        for column in a:
            if column=='eval_time_s':
                continue  # timing is an execution observation, not a reconstruction result
            if pd.api.types.is_numeric_dtype(a[column]) and pd.api.types.is_numeric_dtype(b[column]):
                if not np.allclose(a[column],b[column],rtol=0,atol=1e-14,equal_nan=True):
                    raise ValueError(f'Numerical result differs: {file.name}: {column}')
                if a[column].dtype.kind!='b' and len(a):
                    maximum=max(maximum,float(np.nanmax(np.abs(a[column]-b[column]))))
            elif a[column].astype(str).tolist()!=b[column].astype(str).tolist():
                raise ValueError(f'Categorical/reliability result differs: {file.name}: {column}')
        checks.append(dict(file=file.relative_to(ROOT).as_posix(),n_rows=len(a),
            n_columns_compared=len(a.columns)-int('eval_time_s' in a),max_numeric_difference=maximum,
            excluded_columns=['eval_time_s'] if 'eval_time_s' in a else [],passed=True))
    result=dict(n_official_settings=200,n_method_csv_files=len(checks),all_match=True,
                absolute_numeric_tolerance=1e-14,max_numeric_difference=max(c['max_numeric_difference'] for c in checks),checks=checks)
    output=ROOT/'results/validation/full_version_comparison.json'
    output.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(f'All {len(checks)} CSVs match, 200 method-settings; max numerical difference {result["max_numeric_difference"]}')
    return 0


if __name__=='__main__':raise SystemExit(main())
