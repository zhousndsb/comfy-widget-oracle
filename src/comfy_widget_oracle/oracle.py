"""Ask the real ComfyUI frontend what it sends to the server for a workflow.

The ground truth is `app.graphToPrompt().output` after `app.loadGraphData(workflow)` — the
same path a saved workflow takes when someone opens it and hits Queue.

Important: load the workflow. Creating the node with `LiteGraph.createNode()` instead gives
different values (the frontend caches combo values by widget name across node types, and a
fresh node has no saved widgets_values). The load path is the one that matters.
"""

from __future__ import annotations

import json
from typing import Any

from .cdp import Browser

_LOAD_AND_PROMPT = (
    "(async () => {{ app.graph.clear(); await app.loadGraphData({}); "
    "const p = await app.graphToPrompt(); return JSON.stringify(p.output); }})()"
)


def _load_and_prompt_js(wf: str) -> str:
    return _LOAD_AND_PROMPT.format(wf)


def prompt_for_workflow(browser: Browser, workflow: dict[str, Any]) -> dict[str, Any]:
    """Load `workflow` into the page and return graphToPrompt().output."""
    js = _load_and_prompt_js(json.dumps(workflow, ensure_ascii=False))
    raw = browser.eval(js, await_promise=True)
    return json.loads(raw) if raw else {}


def sweep(browser: Browser, inputs: list[dict[str, Any]], progress: bool = True) -> list[dict[str, Any]]:
    """Run the oracle over a list of {type, workflow} entries."""
    out: list[dict[str, Any]] = []
    for i, item in enumerate(inputs):
        wf = json.dumps(item["workflow"], ensure_ascii=False)
        js = _load_and_prompt_js(wf)
        try:
            raw = browser.eval(js, await_promise=True)
            output = json.loads(raw) if raw else None
        except Exception as exc:  # noqa: BLE001
            output = {"__error__": str(exc)[:500]}
        out.append({"type": item["type"], "output": output})
        if progress and (i + 1) % 100 == 0:
            print(f"  {i + 1}/{len(inputs)}", flush=True)
    return out


def schema_defaults(object_info: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Map node type -> {widget name: default value} from object_info.

    Used only to build an input workflow per node type; the oracle itself never trusts it.
    """
    out: dict[str, dict[str, Any]] = {}
    for type_name, node in object_info.items():
        inp = node.get("input") or {}
        per: dict[str, Any] = {}
        for section in ("required", "optional"):
            for name, spec in (inp.get(section) or {}).items():
                if not isinstance(spec, list) or not spec:
                    continue
                kind = spec[0]
                meta = spec[1] if len(spec) > 1 and isinstance(spec[1], dict) else {}
                if isinstance(kind, list):
                    # Older object_info shape for combos: [[option, ...], {meta}]
                    if kind:
                        per[name] = kind[0]
                elif kind == "COMBO":
                    value = meta.get("default")
                    if value is None:
                        options = meta.get("options")
                        if isinstance(options, list) and options:
                            value = options[0]
                    if value is not None:
                        per[name] = value
                elif kind == "COMFY_DYNAMICCOMBO_V3" or (isinstance(kind, str) and "COMBO_V3" in kind):
                    options = meta.get("options") or []
                    if options:
                        per[name] = options[0].get("key")
                        sub = options[0].get("inputs") or {}
                        for sec in ("required", "optional"):
                            for sname, sspec in (sub.get(sec) or {}).items():
                                if isinstance(sspec, list) and sspec:
                                    sm = sspec[1] if len(sspec) > 1 and isinstance(sspec[1], dict) else {}
                                    sv = sm.get("default")
                                    if sv is None and sspec[0] == "COMBO":
                                        so = sm.get("options")
                                        if isinstance(so, list) and so:
                                            sv = so[0]
                                    if sv is not None:
                                        per[f"{name}.{sname}"] = sv
                else:
                    value = meta.get("default")
                    if value is not None:
                        per[name] = value
        if per:
            out[type_name] = per
    return out


BUILD_JS = r"""
(async (defaultsJson) => {
  const defaults = JSON.parse(defaultsJson);
  const reg = LiteGraph.registered_node_types || {};
  const out = [];
  const g = app.graph;
  for (const type of Object.keys(reg)) {
    let n;
    try { n = LiteGraph.createNode(type); } catch (e) { continue; }
    if (!n || !n.widgets || !n.widgets.length) continue;
    try { g.clear(); g.add(n); } catch (e) { out.push({type, error: "add:" + e}); continue; }
    const d = defaults[type] || {};
    for (const w of n.widgets) {
      if (Object.prototype.hasOwnProperty.call(d, w.name)) {
        try { w.value = d[w.name]; } catch (e) {}
      }
    }
    let r;
    try { r = await app.graphToPrompt(); }
    catch (e) { out.push({type, error: String(e && e.message || e)}); continue; }
    out.push({type, workflow: r.workflow});
  }
  return JSON.stringify(out);
})(%s)
"""


def build_inputs(browser: Browser, object_info: dict[str, Any]) -> list[dict[str, Any]]:
    """Build one default-workflow JSON per widget-bearing node type, via the live frontend."""
    defaults = schema_defaults(object_info)
    js = BUILD_JS % json.dumps(json.dumps(defaults))
    raw = browser.eval(js, await_promise=True)
    data = json.loads(raw)
    return [d for d in data if "workflow" in d]
