#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Run bounded interface controls, impacted development tests, or complete suites.

Usage: python3 scripts/run_tests.py --profile control|development|full [--list]
Inputs: maintained catalog and explicit changed paths or Git baseline.
Outputs: selected commands and subprocess test output. Exit status preserves any
failed test invocation; selection/configuration errors return 2.
"""
from __future__ import annotations

import argparse
from importlib import import_module, metadata
import json
from pathlib import Path
import subprocess
import sys

try:
    from . import test_selection
except ImportError:
    import test_selection


def python_selection(root, catalog, profile, changed, *, input_selectors=None):
    """Return (selectors, reason) for maintained Python tests in ``root``.

    ``catalog`` supplies explicit classifications and control nodes; ``profile``
    is control, development or full. ``changed`` contains root-relative changed
    resources used only by development. Full includes every catalogued module.
    Invalid changed paths raise ValueError through impact selection. Optional
    ``input_selectors`` receives per-input development selections from the
    same dependency analysis, before their aggregate union.
    """
    if profile == 'control':
        return sorted(catalog['control']), 'Curated semantic interface controls (positive and negative cases)'
    if profile == 'full':
        return sorted(catalog['modules']), 'Complete maintained Python suite, including slow and six-layer progression'
    return test_selection.select_impacted(root, catalog, changed, input_selectors=input_selectors)



def _deferred_e2e(catalog, profile, selectors, reason, categories, input_selectors):
    if profile != 'development' or categories or reason.startswith('Unknown impact:'):
        return []
    overrides = catalog.get('node_tags', {})
    e2e_modules = {name for name, entry in catalog['modules'].items() if entry['category'] == 'e2e'}
    e2e_nodes = {}
    non_e2e_overrides = set()
    for node, entry in overrides.items():
        module = node.split('::')[0]
        if entry['category'] == 'e2e':
            e2e_nodes.setdefault(module, set()).add(node)
        else:
            non_e2e_overrides.add(module)
    e2e_test_files = e2e_modules | e2e_nodes.keys()
    # Direct edits to an E2E-bearing module retain its regression obligations.
    if e2e_test_files & input_selectors.keys():
        return []

    def coverage(affected):
        deferred, has_other_checks = set(), False
        for selector in affected:
            if '::' in selector:
                if 'e2e' in test_selection.tags_for_node(catalog, selector):
                    deferred.add(selector)
                else:
                    has_other_checks = True
            elif selector in e2e_modules:
                deferred.add(selector)
                has_other_checks |= selector in non_e2e_overrides
            else:
                has_other_checks = True
                deferred.update(e2e_nodes.get(selector, ()))
        return deferred, has_other_checks

    # Evaluate each changed input before taking the selection union. A useful
    # contract test for one input does not cover an E2E-only second input.
    for affected in input_selectors.values():
        e2e, has_other_checks = coverage(affected)
        if e2e and not has_other_checks:
            return []
    deferred, has_other_checks = coverage(selectors)
    return sorted(deferred) if has_other_checks else []


def _check_full_python_environment(root):
    requirements = '.ai/setup/web/requirements-read-only.txt'
    pins = {}
    required = {'mcp', 'mcp-types'}
    for line in (root / requirements).read_text(encoding='utf-8').splitlines():
        name, separator, version = line.strip().partition('==')
        if separator and name in required:
            pins[name] = version
    if set(pins) != required:
        raise ValueError(f'Complete Python verification requires the maintained MCP pins in {requirements}')
    problems = []
    for name, expected in sorted(pins.items()):
        try:
            installed = metadata.version(name)
        except metadata.PackageNotFoundError:
            installed = 'missing'
        if installed != expected:
            problems.append(f'{name}=={expected} required (installed: {installed})')
    if not problems:
        try:
            import_module('mcp')
            import_module('mcp.types')
        except ImportError as exc:
            problems.append(f'MCP SDK import failed: {exc}')
    if problems:
        raise ValueError('Complete Python test environment is missing required MCP prerequisites: '
                         + '; '.join(problems) + f'. Prepare the test environment with {sys.executable} -m pip install -r {requirements}')


def main(argv=None):
    """Select and run suites; return their exit status, or 2 for invalid selection/configuration.

    ``argv`` is an optional CLI argument list. ``--list`` prints the plan without
    executing tests. Categories combine with OR and intersect profile selection.
    Native and Python suites run sequentially; no pass receipt is manufactured.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--profile', choices=('control', 'development', 'full'), default='control')
    parser.add_argument('--scope', choices=('python', 'native', 'all'), default='all')
    parser.add_argument('--changed', action='append', default=[])
    parser.add_argument('--base')
    parser.add_argument('--category', choices=sorted(test_selection.TAGS), action='append', default=[])
    parser.add_argument('--list', action='store_true')
    args = parser.parse_args(argv)
    root = args.root.resolve()
    try:
        if args.base and args.changed:
            raise ValueError('--base and --changed are mutually exclusive')
        if args.profile != 'development' and (args.base or args.changed):
            raise ValueError('--base/--changed require --profile development')
        if (args.profile == 'full' and args.scope in ('python', 'all') and not args.list
                and not args.category):
            _check_full_python_environment(root)
        changed = (args.changed or test_selection.changed_paths(root, args.base)) if args.profile == 'development' else []
        catalog = test_selection.load_catalog(root)
        missing = set(test_selection.maintained_modules(root)) - set(catalog['modules'])
        stale = {name for name in catalog['modules'] if not (root / name).is_file()}
        if missing or stale:
            raise ValueError(f'Test catalog mismatch; add {sorted(missing)}, remove {sorted(stale)}')
        commands = []
        if args.scope in ('python', 'all'):
            input_selectors = {} if args.profile == 'development' and not args.category else None
            selectors, reason = python_selection(root, catalog, args.profile, changed, input_selectors=input_selectors)
            print(f'Python: {reason}; {len(selectors)} selectors', flush=True)
            if selectors:
                deferred = _deferred_e2e(catalog, args.profile, selectors, reason, args.category, input_selectors or {})
                marker = ' or '.join(args.category)
                if deferred:
                    print('Python: Deferred E2E coverage until explicit E2E or full verification: ' + ', '.join(deferred), flush=True)
                    marker = 'not e2e'
                command = [sys.executable, '-u', '-m', 'pytest', '-q', '--strict-markers', '--durations=10']
                if marker:
                    command += ['-m', marker]
                command += selectors
                commands.append(command)
        if args.scope in ('native', 'all') and (args.profile != 'development' or changed):
            command = ['node', 'apps/fabric-explorer/tools/test-selection.mjs', '--profile', args.profile]
            for path in changed:
                command += ['--changed', path]
            for tag in args.category:
                command += ['--category', tag]
            if args.list:
                command += ['--list']
            commands.append(command)
        for command in commands:
            print(json.dumps(command), flush=True)
            if args.list and command[0] != 'node':
                continue
            status = subprocess.run(command, cwd=root).returncode
            if status:
                return status
        return 0
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f'Test selection error: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
