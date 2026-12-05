"""Reproduce Module D's official vehicle study.

Substantial AI assistance: Codex helped organize this runner and retained D code.
The numerical metric and reliability implementations are reused unchanged.
"""
from pathlib import Path
import argparse
import json
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT/'experiments'), str(ROOT/'src')]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--stability', action='store_true', help='Also rerun official 200-setting R and 18-pair q checks')
    parser.add_argument('--b-root', type=Path, help='Original extracted B_Delivery_to_D_updated source root')
    parser.add_argument('--e-root', type=Path, help='Original extracted Part_E/E_module source root')
    args = parser.parse_args(argv)
    if args.stability and (args.b_root is None or args.e_root is None):
        parser.error('--stability requires --b-root and --e-root (see README)')
    from data_loader import Dataset
    from final_workflow import METHODS, evaluate_main, compare_main
    from investigate_tracing_artefacts import main as tracing_main
    from qa import run_qa
    import environment
    validation = ROOT/'results/validation'
    validation.mkdir(parents=True, exist_ok=True)
    record = {'environment': environment.collect(), 'stages': []}

    def stage(name, action):
        started = time.perf_counter()
        rc = action()
        record['stages'].append({'stage': name, 'exit_code': int(rc or 0), 'seconds': time.perf_counter()-started})
        (validation/'run.json').write_text(json.dumps(record, indent=2), encoding='utf-8')
        if rc:
            raise RuntimeError(f'{name} failed with exit {rc}')
        print(f'[D] {name}: passed in {record["stages"][-1]["seconds"]:.1f}s', flush=True)

    def qa_stage():
        result = run_qa(raster_check=True, verbose=False)
        summary = result['summary']
        small = {'n_vehicles': summary['n_samples_loaded'], 'total_checks': summary['total_checks'],
                 'counts': summary['counts'], 'qa_passed': summary['qa_passed'],
                 'raster_vs_mask_ext': summary['raster_vs_mask_ext']}
        (validation/'dataset_qa.json').write_text(json.dumps(small, indent=2, default=str), encoding='utf-8')
        return int(not summary['qa_passed'])

    stage('Dataset/reference-mask QA', qa_stage)
    for method in METHODS:
        stage(method+' evaluation', lambda m=method: evaluate_main(['--method-id', m]))
    stage('Paired vehicle statistics and research figures', lambda: compare_main([]))
    stage('Tracing: complete official 100-curve B grid', lambda: tracing_main([]))
    if args.stability:
        from official_stability import stability_main
        from official_q_stability import main as q_main
        stage('Official R-doubling: 200 settings', lambda: stability_main([]))
        stage('Official q-doubling: 18 paired checks', lambda: q_main(['--b-root', str(args.b_root.resolve()), '--e-root', str(args.e_root.resolve())]))
        from final_figures import stability_figure
        stage('Numerical stability figure', lambda: stability_figure(ROOT/'figures'))
    print('[D] Research outputs: results/official/, results/stability/, reports/, figures/', flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
