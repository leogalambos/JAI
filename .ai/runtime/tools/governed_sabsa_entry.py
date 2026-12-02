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
