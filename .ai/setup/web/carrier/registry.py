# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Closed host-owned execution carrier registry shared by enrollment and settlement."""

from types import MappingProxyType

from .anthropic_api import AnthropicCarrier
from .claude import ClaudeCarrier
from .codex import CodexCarrier
from .openai_api import OpenAICarrier

CARRIERS = MappingProxyType({
    carrier.provider: carrier for carrier in (CodexCarrier, ClaudeCarrier, OpenAICarrier, AnthropicCarrier)
})
