# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Ownership-aware provider settings updates shared by install and uninstall."""

from copy import deepcopy


def hook_cmds(entry):
    """Return nonempty command strings from one provider hook entry."""
    return {hook.get("command") for hook in entry.get("hooks", [])
            if isinstance(hook, dict) and hook.get("command")}


def _equivalent_setting(entry, requested):
    return (isinstance(entry, dict)
            and {key: value for key, value in entry.items() if key != "hooks"}
            == {key: value for key, value in requested.items() if key != "hooks"}
            and all(hook in entry.get("hooks", []) for hook in requested.get("hooks", [])))


def merge_snippet(current, snippet):
    """Merge managed permissions and hooks, recording only newly added values.

    Args:
        current: Existing provider settings, which remain unmodified.
        snippet: Desired package permissions and hook entries.
    Returns:
        Updated settings and an ownership record with exact added hook entries.
        Command lists remain available for older installer state readers.
    """
    current = deepcopy(current)
    added = {"permissions": {}, "hooks": {}}
    for key, values in snippet.get("permissions", {}).items():
        existing = current.setdefault("permissions", {}).setdefault(key, [])
        for value in values:
            if value not in existing:
                existing.append(value)
                added["permissions"].setdefault(key, []).append(value)
        if not existing:
            current["permissions"].pop(key, None)
    if current.get("permissions") == {}:
        current.pop("permissions")
    for event, entries in snippet.get("hooks", {}).items():
        existing = current.setdefault("hooks", {}).setdefault(event, [])
        for entry in entries:
            if any(_equivalent_setting(candidate, entry) for candidate in existing):
                continue
            existing.append(deepcopy(entry))
            added["hooks"].setdefault(event, []).extend(sorted(hook_cmds(entry)))
            added.setdefault("hook_entries", {}).setdefault(event, []).append(deepcopy(entry))
    if current.get("hooks") == {}:
        current.pop("hooks")
    return current, added


def _remove_legacy_hooks(entries, commands):
    # Old manifests contain command strings only. Multiple candidates cannot
    # establish ownership of a specific matcher or separately configured hook.
    for command in set(commands):
        matches = [(entry, hook) for entry in entries if isinstance(entry, dict) for hook in entry.get("hooks", [])
                   if isinstance(hook, dict) and hook.get("command") == command]
        if len(matches) != 1:
            continue
        entry, hook = matches[0]
        entry["hooks"].remove(hook)
        if not entry["hooks"]:
            entries.remove(entry)


def remove_recorded_json(current, record):
    """Remove only recorded package-owned additions from provider settings.

    Args:
        current: Existing settings, which remain unmodified.
        record: Install-state ownership record; old command-only records are supported.
    Returns:
        A modified copy preserving unrelated and locally edited hook entries.
        Ambiguous matches in a legacy record are preserved.
    """
    current = deepcopy(current)
    permissions = current.get("permissions", {})
    for key, values in (record.get("permissions") or {}).items():
        existing = permissions.get(key, [])
        for value in values:
            if value in existing:
                existing.remove(value)
        if not existing:
            permissions.pop(key, None)
    if current.get("permissions") == {}:
        current.pop("permissions")
    hooks = current.get("hooks", {})
    exact_entries = record.get("hook_entries") or {}
    for event, commands in (record.get("hooks") or {}).items():
        existing = hooks.get(event, [])
        if event in exact_entries:
            for entry in exact_entries[event]:
                if entry in existing:
                    existing.remove(entry)
        else:
            _remove_legacy_hooks(existing, commands)
        if not existing:
            hooks.pop(event, None)
    if current.get("hooks") == {}:
        current.pop("hooks")
    return current
