# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Validate reviewed SABSA input requirements and compute their delivery impact."""

from collections import defaultdict
from graphlib import CycleError, TopologicalSorter
import re

FORMAT = "jai.sabsa-input-gaps/1"
_UNRESOLVED = {"missing", "unknown"}
_STATES = _UNRESOLVED | {"available", "not-applicable"}
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]*")
_CELL = re.compile(r"L[1-6]\.[1-6]")


def _record(value, keys, label):
    if not isinstance(value, dict) or set(value) != set(keys.split()):
        raise ValueError(f"{label} must contain exactly these keys: {keys}")


def _text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be nonempty text")


def _id(value, label):
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ValueError(f"{label} must be a stable identifier")


def _index(items, keys, kind):
    if not isinstance(items, list):
        raise ValueError(f"{kind}s must be an array")
    indexed = {}
    for item in items:
        _record(item, keys, kind)
        value = item["id"]
        _id(value, kind + " id")
        if value in indexed:
            raise ValueError(f"Duplicate {kind} id: {value}")
        indexed[value] = item
    return indexed


def _outputs(items):
    outputs = _index(items, "id cell artifact field prerequisites required_for_approval", "Output")
    graph = {}
    targets = set()
    for identifier, row in outputs.items():
        if not isinstance(row["cell"], str) or not _CELL.fullmatch(row["cell"]):
            raise ValueError(f"Invalid matrix coordinate for output {identifier}")
        _text(row["artifact"], f"Output {identifier} artifact")
        if row["field"] is not None:
            _text(row["field"], f"Output {identifier} field")
        target = (row["cell"], row["artifact"], row["field"])
        if target in targets:
            raise ValueError(f"Duplicate consumer target for output {identifier}")
        targets.add(target)
        if not isinstance(row["required_for_approval"], bool):
            raise ValueError(f"Output {identifier} requires a boolean required_for_approval")
        prerequisites = row["prerequisites"]
        if not isinstance(prerequisites, list) or any(
            not isinstance(item, str) or item not in outputs for item in prerequisites
        ) or len(set(prerequisites)) != len(prerequisites):
            raise ValueError(f"Output {identifier} requires unique known output prerequisites")
        graph[identifier] = prerequisites
    try:
        order = list(TopologicalSorter(graph).static_order())
    except CycleError as error:
        raise ValueError("The confirmed output prerequisites contain a cycle") from error
    return outputs, graph, order


def _input_effects(items, outputs):
    inputs = _index(items, "id needed owner acceptable_source state basis consumers", "Input")
    effects = {"creation": defaultdict(set), "approval": defaultdict(set)}
    for identifier, row in inputs.items():
        for field in ("needed", "owner", "acceptable_source", "basis"):
            _text(row[field], f"Input {identifier} {field}")
        state = row["state"]
        if not isinstance(state, str) or state not in _STATES:
            raise ValueError(f"Invalid state for input {identifier}")
        if not isinstance(row["consumers"], list) or not row["consumers"]:
            raise ValueError(f"Input {identifier} requires a consumer")
        seen = set()
        for consumer in row["consumers"]:
            _record(consumer, "output effect", "Consumer")
            output = consumer["output"]
            effect = consumer["effect"]
            if (not isinstance(output, str) or output not in outputs
                    or not isinstance(effect, str) or effect not in effects):
                raise ValueError(f"Unknown output or effect for input {identifier}")
            if (output, effect) in seen:
                raise ValueError(f"Duplicate consumer for input {identifier} and output {output}")
            seen.add((output, effect))
            if state in _UNRESOLVED:
                effects[effect][output].add(identifier)
    return inputs, effects


def assess(assessment: dict, decisions: list[str]) -> dict:
    """Return the effects of reviewed inputs and explicit decisions on output availability.

    Inputs in the assessment represent professional observations about a named
    scope. Output prerequisites are confirmed creation dependencies. Decisions
    identify unresolved inputs the operator chose to continue without. The
    report never grants approval or removes a dependency.
    Raises ValueError for malformed evidence, unknown decisions or cyclic dependencies.
    """
    _record(assessment, "format scope outputs inputs", "Assessment")
    if assessment["format"] != FORMAT:
        raise ValueError(f"Expected assessment format {FORMAT}")
    _text(assessment["scope"], "Assessment scope")
    outputs, graph, order = _outputs(assessment["outputs"])
    inputs, effects = _input_effects(assessment["inputs"], outputs)
    if not isinstance(decisions, list) or any(
        not isinstance(item, str) or item not in inputs or inputs[item]["state"] not in _UNRESOLVED
        for item in decisions
    ):
        raise ValueError("Each continuation decision must name an unresolved input")
    declined = set(decisions)
    for output in order:
        for prerequisite in graph[output]:
            effects["creation"][output].update(effects["creation"][prerequisite])

    rows = []
    for identifier, item in outputs.items():
        creation = effects["creation"][identifier]
        approval = effects["approval"][identifier]
        if item["required_for_approval"]:
            approval.update(creation)
        rows.append({
            **item,
            "creation_blocked_by": sorted(creation),
            "approval_blocked_by": sorted(approval),
            "creation": ("omit" if creation <= declined else "blocked") if creation else "ready",
        })
    return {
        "scope": assessment["scope"],
        "inputs": list(inputs.values()),
        "continue_without": sorted(declined),
        "outputs": rows,
    }
