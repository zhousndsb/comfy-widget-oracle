"""Diff a frontend graphToPrompt() output against comfy-cli's convert_ui_to_api() output."""

from __future__ import annotations

from typing import Any

MISSING = object()


def normalize(prompt_output: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    """Keep only class_type and inputs, sorted, node ids as strings."""
    out: dict[str, dict[str, Any]] = {}
    for nid, node in (prompt_output or {}).items():
        if not isinstance(node, dict):
            continue
        inputs = node.get("inputs") or {}
        out[str(nid)] = {
            "class_type": node.get("class_type"),
            "inputs": {k: inputs[k] for k in sorted(inputs)},
        }
    return out


def compare_outputs(expected: dict[str, Any] | None, actual: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Return one dict per difference: field is '<node>' or '<class_type>' or an input name."""
    exp, act = normalize(expected), normalize(actual)
    diffs: list[dict[str, Any]] = []
    for nid in sorted(set(exp) | set(act)):
        a, b = exp.get(nid), act.get(nid)
        if a is None or b is None:
            diffs.append({"node": nid, "field": "<node>", "expected": a, "actual": b})
            continue
        if a["class_type"] != b["class_type"]:
            diffs.append(
                {"node": nid, "field": "<class_type>", "expected": a["class_type"], "actual": b["class_type"]}
            )
        for key in sorted(set(a["inputs"]) | set(b["inputs"])):
            av, bv = a["inputs"].get(key, MISSING), b["inputs"].get(key, MISSING)
            if av is MISSING:
                av = "<missing>"
            if bv is MISSING:
                bv = "<missing>"
            if av != bv:
                diffs.append({"node": nid, "field": key, "expected": av, "actual": bv})
    return diffs


def convert_with_comfy_cli(workflow: dict[str, Any], object_info: dict[str, Any]) -> dict[str, Any]:
    """comfy-cli's own UI->API conversion. Needs `comfy-cli` importable in this interpreter."""
    from comfy_cli.workflow_to_api import convert_ui_to_api

    return convert_ui_to_api(workflow, object_info)


def check_workflow(
    workflow: dict[str, Any], oracle_output: dict[str, Any], object_info: dict[str, Any]
) -> list[dict[str, Any]]:
    """Convert `workflow` with comfy-cli and diff against the oracle's prompt output."""
    actual = convert_with_comfy_cli(workflow, object_info)
    return compare_outputs(oracle_output, actual)
