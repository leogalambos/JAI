# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise the role gate contract and verify every bound script projection."""
import json
from pathlib import Path
import re
import subprocess
import sys

import pytest

SKILLS = Path(__file__).resolve().parents[1] / '.ai/skills'
CANONICAL = SKILLS / 'it-roles-analysis/scripts/check_gates.py'
SURVEY = SKILLS / 'it-roles-quality-and-testing/scripts/repo_survey.py'


def test_gate_bindings_match_canonical_script():
    """Each declaring skill must ship the exact implementation and a real gate reference."""
    declared = {skill.parent for skill in SKILLS.glob('it-roles-*/SKILL.md')
                if 'scripts/check_gates.py' in skill.read_text()}
    projected = {path.parents[1] for path in SKILLS.glob('it-roles-*/scripts/check_gates.py')}
    assert declared == projected
    assert CANONICAL.parents[1] in declared
    for skill in sorted(declared):
        assert (skill / 'scripts/check_gates.py').read_bytes() == CANONICAL.read_bytes(), skill
        assert any(re.search(r'^\s*- \[[ xX]\] \*\*G1\.\*\*', ref.read_text(), re.M)
                   for ref in (skill / 'references').glob('*.md')), skill


@pytest.mark.parametrize('verdict,expected', [
    ('G1: pass\nG2: fail - owner Dana', 'fail=1'),
    ('G1: pass\nG2: waived by Dana until 2026-12-15', 'waived=1'),
    ('G1: pass', 'no verdict'),
    ('G1: pass\nG2: failed', 'no remediation owner'),
    ('G1: pass\nG2: waived by Dana', 'without an expiry'),
    ('G1: pass\nG2: pass\nG3: pass', 'does not declare'),
    ('G1: pass\nG2: maybe', 'not pass'),
])
def test_check_gates_cli(tmp_path, verdict, expected):
    """Distinguish accountable verdicts from missing, unknown or incomplete decisions."""
    skill = tmp_path / 'SKILL.md'
    skill.write_text('- [ ] **G1.** Scope\n- [ ] **G2.** Evidence\n')
    result = subprocess.run([sys.executable, CANONICAL, '--skill', tmp_path, '-'],
                            input=verdict, text=True, capture_output=True, timeout=15)
    assert result.returncode == (0 if expected.endswith('=1') else 1)
    assert expected in result.stdout + result.stderr


def test_repo_survey_cli(tmp_path):
    """Measure a disposable repository without counting build outputs or inventing history."""
    (tmp_path / 'app.py').write_text('# TODO\npass')
    (tmp_path / 'test_app.py').write_text('pass')
    (tmp_path / 'requirements.txt').write_text('')
    (tmp_path / 'build').mkdir()
    (tmp_path / 'build/ignored.py').write_text('pass')
    result = subprocess.run([sys.executable, SURVEY, tmp_path, '--json'],
                            text=True, capture_output=True, timeout=15, check=True)
    stats = json.loads(result.stdout)
    assert stats['code_lines'] == 2 and stats['test_lines'] == 1
    assert stats['test_to_code_ratio'] == 0.5
    assert stats['markers'] == {'TODO': 1}
    assert stats['manifests'] == ['requirements.txt']
    assert stats['churn_hotspots'] == [] and stats['commits_in_window'] == 0
