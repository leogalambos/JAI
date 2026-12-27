#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Start or resume SABSA over the selected provider's governed carrier."""

import argparse
import json
import sys
from pathlib import Path


def main(argv=None):
    """Pass the dedicated SABSA invocation to an explicitly selected transport.

    Args:
        argv: Arguments starting with the required transport selector, or None
            to read the current process arguments.
    Returns:
        The selected carrier's status code.
    Raises:
        SystemExit: The selector or carrier arguments are invalid.
        ValueError: The carrier cannot use the supplied session or inputs.
        OSError: A required local asset or provider transport is unavailable.
    """
    parser = argparse.ArgumentParser(description=__doc__, add_help=False)
    parser.add_argument('--transport', required=True, choices=('codex', 'claude'))
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments in (['-h'], ['--help']):
        parser.print_help()
        return 0
    selector_length = 1 if arguments and arguments[0].startswith('--transport=') else 2
    args = parser.parse_args(arguments[:selector_length])
    if arguments[selector_length:selector_length + 1] in (['methodology'], ['revise']):
        import governed_layered as layered
        import governed_routing as routing
        import operator_actions as operator

        inspect = arguments[selector_length] == 'methodology'
        revision = argparse.ArgumentParser(description='Inspect or propose an enrolled methodology')
        revision.add_argument('--session', required=True)
        if inspect:
            revision.add_argument('--proposal', help='Recover the latest unsigned decision for an exact proposal')
            revision.add_argument('--expected-head')
        else:
            revision.add_argument('--framework-selection', required=True)
            revision.add_argument('--expected-head', required=True)
            revision.add_argument('--previous', required=True)
            revision.add_argument('--reason', required=True)
            revision.add_argument('--evidence', action='append', required=True)
        options = revision.parse_args(arguments[selector_length + 1:])
        session_type = layered.ClaudeLayeredSession if args.transport == 'claude' else layered.LayeredSession
        session = session_type.open(options.session)
        routing.require_sabsa_session(session.store, args.transport)
        if inspect:
            result = session.methodology(options.proposal, options.expected_head)
        else:
            result = session.propose_methodology(operator.regular(options.framework_selection),
                expected_head=options.expected_head, previous=options.previous,
                reason=options.reason, evidence=options.evidence)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    if args.transport == 'codex':
        import governed_codex_carrier as carrier

        return carrier.main(arguments[selector_length:], sabsa=True,
                            launcher=(str(Path(__file__).resolve()), '--transport', 'codex'))
    import governed_layered as carrier

    return carrier.main(arguments[selector_length:], sabsa=True)


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, TypeError) as error:
        if '--json' in sys.argv[1:]:
            print(json.dumps({'status': 'reconcile', 'error': str(error)}, ensure_ascii=False))
        else:
            print(json.dumps({'error': {'code': getattr(error, 'code', 'P_CONTEXT'),
                                        'message': str(error)}}, ensure_ascii=False), file=sys.stderr)
        raise SystemExit(2)
