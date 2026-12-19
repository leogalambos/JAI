#!/usr/bin/env sh
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
# Install/update JAI using a selected Python, preserving its inherited PATH.
# Usage: [JAI_PYTHON=/absolute/path/to/python] bash ./install.sh [installer options]
# Inputs: package files, installer arguments, PATH and optional JAI_PYTHON.
# Outputs: installation diagnostics or paths to explicit local export files.
# Exit: selected Python/installer exit status; nonzero if Python is unavailable.
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
for argument do
    case "$argument" in
        --e*)
            # The installer parser also accepts unambiguous long-option prefixes.
            case --export-chatgpt-lite:--export-jai-lite-modular:--export-jai-sabsa-draft:--export-chatgpt-mcp-b-read:--export-chatgpt-mcp-read-only:--export-chatgpt-persistent-workflow-management:--export-jai-governed-workflow-execution-preview:--export-jai-governed-workflow-execution in
                "${argument%%=*}"*|*:"${argument%%=*}"*)
                    export PYTHONDONTWRITEBYTECODE=1
                    break
                    ;;
            esac
            ;;
    esac
done
exec "${JAI_PYTHON:-python3}" "$HERE/.ai/setup/installer.py" "$@"
