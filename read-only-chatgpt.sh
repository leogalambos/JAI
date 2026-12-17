#!/usr/bin/env sh
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# Run the private ChatGPT read-only operator commands using JAI_PYTHON or python3.
# Usage: [JAI_PYTHON=PATH] sh read-only-chatgpt.sh COMMAND [OPTIONS]
# Reads reviewed local inputs and returns the selected command's exit status.
# Only the explicit start command launches the service and OpenAI tunnel.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
unset PYTHONHOME PYTHONUSERBASE PYTHONPLATLIBDIR
export PYTHONPATH="$root/.ai/setup/web:$root/.ai/runtime/tools"
exec "${JAI_PYTHON:-python3}" -B -P -s -m read_only_operator "$@"
