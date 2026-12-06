"""Regression checks for strict q-study source identity and the reviewed E adapter."""
import hashlib
import json
import shutil
from pathlib import Path

import pytest

from official_q_stability import verify_external_source

ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT/'configs/official_q_sources.lock.json').read_text())
SOURCES = {'B': ROOT.parent/'B_Delivery_to_D_updated',
           'E': ROOT.parent/'Part_E/E_module'}


@pytest.mark.parametrize('member', ['B', 'E'])
def test_repository_sources_match_reviewed_lock(member):
    if not SOURCES[member].is_dir():
        pytest.skip('External member source is not included in a standalone D package')
    result = verify_external_source(SOURCES[member], member, LOCK)
    for relative, digest in result['files'].items():
        assert digest == hashlib.sha256((SOURCES[member]/relative).read_bytes()).hexdigest()
    if member == 'B':
        assert result['matches_archive_source']
        assert result['approved_source_differences'] == []
    else:
        for difference in result['approved_source_differences']:
            assert difference['file'] == 'src/adapters.py'
            assert difference['actual_sha256'] in LOCK['E']['compatible_files']['src/adapters.py']
            assert difference['archive_sha256'] == LOCK['E']['files']['src/adapters.py']


@pytest.mark.parametrize('member,relative', [
    ('B', 'src/linear_system.py'),
    ('B', 'src/periodic_spline.py'),
    ('E', 'src/baseline.py'),
    ('E', 'src/adapters.py'),
])
def test_unreviewed_source_changes_are_rejected(tmp_path, member, relative):
    if not SOURCES[member].is_dir():
        pytest.skip('External member source is not included in a standalone D package')
    for name in LOCK[member]['files']:
        dest = tmp_path/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SOURCES[member]/name, dest)
    changed = tmp_path/relative
    changed.write_bytes(changed.read_bytes() + b'\n# unreviewed change\n')
    with pytest.raises(ValueError, match='source version mismatch'):
        verify_external_source(tmp_path, member, LOCK)


def test_original_source_remains_accepted_and_actual_variant_is_recorded(tmp_path):
    original, reviewed = b'original adapter\n', b'reviewed helper addition\n'
    original_hash = hashlib.sha256(original).hexdigest()
    reviewed_hash = hashlib.sha256(reviewed).hexdigest()
    relative = 'src/adapters.py'
    file = tmp_path/relative
    file.parent.mkdir()
    lock = {'E': {'archive': 'original.zip', 'archive_sha256': 'archive identity',
                  'files': {relative: original_hash},
                  'compatible_files': {relative: {reviewed_hash: 'reviewed helper only'}}}}
    file.write_bytes(original)
    result = verify_external_source(tmp_path, 'E', lock)
    assert result['matches_archive_source']
    assert result['approved_source_differences'] == []
    file.write_bytes(reviewed)
    result = verify_external_source(tmp_path, 'E', lock)
    assert not result['matches_archive_source']
    assert result['files'][relative] == reviewed_hash
    assert result['approved_source_differences'] == [dict(
        file=relative, archive_sha256=original_hash,
        actual_sha256=reviewed_hash, reason='reviewed helper only')]
