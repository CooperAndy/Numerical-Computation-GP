"""Run every documented final-package check, retaining commands, times and exit codes."""
from pathlib import Path
import argparse,hashlib,json,os,subprocess,sys,time
from _bootstrap import ROOT

def verify_inputs():
    manifest=json.loads((ROOT/'archive/input_file_manifest.json').read_text(encoding='utf-8'))
    for row in manifest:
        if hashlib.sha256((ROOT/row['path']).read_bytes()).hexdigest()!=row['sha256']:
            raise ValueError('Input hash mismatch: '+row['path'])
    return len(manifest)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out-dir',default='results/reproduction/rerun');args=ap.parse_args()
    out=Path(args.out_dir)
    if not out.is_absolute():out=ROOT/out
    out.mkdir(parents=True,exist_ok=True)
    n=verify_inputs();print(f'[reproduce] {n} authoritative input files verified',flush=True)
    commands=[['experiments/report_environment.py','--check'],['-m','pytest','--junitxml='+str(out/'pytest.xml')],
      ['experiments/run_dataset_qa.py'],['experiments/run_official_evaluation.py','--method-id','B_Periodic_Cubic_Spline'],
      ['experiments/run_official_evaluation.py','--method-id','E_Periodic_Linear'],['experiments/run_method_comparison.py'],
      ['experiments/run_stability_check.py'],['experiments/investigate_tracing_artefacts.py']]
    runs=[]
    for i,cmd in enumerate(commands):
        start=time.perf_counter();name=f'{i:02d}.log'
        with (out/name).open('w',encoding='utf-8') as f:
            p=subprocess.run([sys.executable,*cmd],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,env=dict(os.environ,PYTHONUTF8='1',PYTHONIOENCODING='utf-8',MPLBACKEND='Agg'))
        runs.append(dict(command=['python',*cmd],exit_code=p.returncode,seconds=time.perf_counter()-start,log=name))
        (out/'execution.json').write_text(json.dumps(runs,indent=2),encoding='utf-8')
        print(f'[reproduce] {cmd}: exit {p.returncode}, {runs[-1]["seconds"]:.1f}s',flush=True)
        if p.returncode:return p.returncode
    verify_inputs();return 0

if __name__=='__main__':raise SystemExit(main())
