"""Locate B's original numerical core from the sibling project directory.

AI assistance disclosure: generated with assistance from OpenAI GPT-6, 2026-11-17.
C must review and rerun before submission.
"""
from pathlib import Path
import sys

C_ROOT = Path(__file__).resolve().parent
GP_ROOT = C_ROOT.parent
DEFAULT_B_ROOT = GP_ROOT / 'B_Delivery_to_D_updated'


def configure_b_path(b_root=None):
    """Make B's unmodified `src` package importable; fail clearly if missing."""
    root = (Path(b_root) if b_root is not None else DEFAULT_B_ROOT).resolve()
    needed = (root / 'src' / 'periodic_spline.py', root / 'src' / 'linear_system.py')
    missing = [str(p) for p in needed if not p.is_file()]
    if missing:
        raise FileNotFoundError(
            'Cannot find B numeric core. Expected sibling GP/B_Delivery_to_D/src/\n'
            + '\n'.join(missing)
            + '\nUse --b-dir to specify the B_Delivery_to_D directory.'
        )
    if str(root) in sys.path:
        sys.path.remove(str(root))
    sys.path.insert(0, str(root))
    # Catch accidental import of an unrelated `src` package.
    existing = sys.modules.get('src')
    if existing is not None:
        module_path = Path(getattr(existing, '__file__', '')).resolve()
        if module_path != root / 'src' / '__init__.py':
            raise RuntimeError(f'Another src package was already imported: {module_path}')
    return root
