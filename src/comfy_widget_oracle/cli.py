"""Command line for comfy-widget-oracle."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import httpx

from .cdp import Browser
from .compare import compare_outputs, convert_with_comfy_cli
from .oracle import build_inputs, prompt_for_workflow, sweep


def fetch_object_info(base_url: str) -> dict[str, Any]:
    response = httpx.get(base_url.rstrip("/") + "/object_info", timeout=180.0, trust_env=False)
    response.raise_for_status()
    return response.json()


def cmd_oracle(args: argparse.Namespace) -> int:
    workflow = json.loads(Path(args.workflow).read_text(encoding="utf-8"))
    with Browser(args.comfy_url, args.browser, args.port) as browser:
        output = prompt_for_workflow(browser, workflow)
    text = json.dumps(output, ensure_ascii=False, indent=1)
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    else:
        print(text)
    return 0


def cmd_build_inputs(args: argparse.Namespace) -> int:
    object_info = fetch_object_info(args.comfy_url)
    with Browser(args.comfy_url, args.browser, args.port) as browser:
        inputs = build_inputs(browser, object_info)
    Path(args.output).write_text(json.dumps(inputs, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {len(inputs)} node-type workflows -> {args.output}")
    return 0


def cmd_sweep(args: argparse.Namespace) -> int:
    inputs = json.loads(Path(args.inputs).read_text(encoding="utf-8"))
    with Browser(args.comfy_url, args.browser, args.port) as browser:
        outputs = sweep(browser, inputs)
    Path(args.output).write_text(json.dumps(outputs, ensure_ascii=False, indent=1), encoding="utf-8")
    errors = [o["type"] for o in outputs if isinstance(o["output"], dict) and "__error__" in o["output"]]
    print(f"wrote {len(outputs)} oracle outputs, {len(errors)} errors -> {args.output}")
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    inputs = json.loads(Path(args.inputs).read_text(encoding="utf-8"))
    oracle = json.loads(Path(args.oracle).read_text(encoding="utf-8"))
    by_type = {entry["type"]: entry["output"] for entry in oracle}
    object_info = fetch_object_info(args.comfy_url)

    same, mismatches, errors = 0, [], []
    for item in inputs:
        node_type = item["type"]
        output = by_type.get(node_type)
        if not output or (isinstance(output, dict) and "__error__" in output):
            errors.append({"type": node_type, "error": "oracle missing"})
            continue
        try:
            actual = convert_with_comfy_cli(item["workflow"], object_info)
        except Exception as exc:  # noqa: BLE001
            errors.append({"type": node_type, "error": f"{type(exc).__name__}: {exc}"[:300]})
            continue
        diffs = compare_outputs(output, actual)
        if diffs:
            mismatches.append({"type": node_type, "diffs": diffs})
        else:
            same += 1

    report = {"same": same, "mismatches": mismatches, "errors": errors}
    Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"total={same + len(mismatches)} same={same} mismatch={len(mismatches)} errors={len(errors)}")
    print(f"report -> {args.output}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser("comfy-widget-oracle")
    parser.add_argument("--comfy-url", default="http://127.0.0.1:8188")
    parser.add_argument("--browser", default=None)
    parser.add_argument("--port", type=int, default=9222)

    sub = parser.add_subparsers(dest="command", required=True)

    p_oracle = sub.add_parser("oracle", help="run graphToPrompt() on one workflow")
    p_oracle.add_argument("workflow")
    p_oracle.add_argument("-o", "--output")
    p_oracle.set_defaults(func=cmd_oracle)

    p_build = sub.add_parser("build-inputs", help="one default workflow per node type")
    p_build.add_argument("-o", "--output", default="sweep-inputs.json")
    p_build.set_defaults(func=cmd_build_inputs)

    p_sweep = sub.add_parser("sweep", help="oracle output for every input workflow")
    p_sweep.add_argument("--inputs", required=True)
    p_sweep.add_argument("-o", "--output", default="sweep-oracle.json")
    p_sweep.set_defaults(func=cmd_sweep)

    p_compare = sub.add_parser("compare", help="diff oracle vs comfy-cli conversion")
    p_compare.add_argument("--inputs", required=True)
    p_compare.add_argument("--oracle", required=True)
    p_compare.add_argument("-o", "--output", default="report.json")
    p_compare.set_defaults(func=cmd_compare)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
