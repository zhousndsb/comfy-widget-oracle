# comfy-widget-oracle

Ground truth for how ComfyUI's frontend turns a UI workflow into a prompt — captured from
the real frontend (a headless Chromium driven over CDP) instead of re-deriving its rules.

`comfy-cli` converts `workflow.json` (UI format) into the API prompt format, and tools like
`comfy-mcp` call through to it. The reference implementation of that conversion is the
frontend itself: `app.loadGraphData(workflow)` followed by `app.graphToPrompt().output`.
This repo records that output and diffs comfy-cli's `convert_ui_to_api()` against it.

## Requirements

- Python 3.10+, `websocket-client`, `httpx` (install with this package)
- a Chromium-based browser (Edge or Chrome; override with `COMFTY_ORACLE_BROWSER=<path>`)
- a running ComfyUI (`--comfy-url`, default `http://127.0.0.1:8188`)
- for `compare`: `comfy-cli` importable in the same interpreter

## Usage

```bash
pip install -e .

# one workflow -> the prompt the frontend would send
python -m comfy_widget_oracle oracle fixtures/loadaudio/workflow.json -o expected.json

# whole install: one default workflow per node type, then the oracle for each
python -m comfy_widget_oracle build-inputs -o fixtures/sweep-inputs.json
python -m comfy_widget_oracle sweep --inputs fixtures/sweep-inputs.json -o fixtures/sweep-oracle.json

# diff comfy-cli's convert_ui_to_api() against the oracle
python -m comfy_widget_oracle compare \
    --inputs fixtures/sweep-inputs.json --oracle fixtures/sweep-oracle.json \
    -o reports/sweep-report.json
```

`build-inputs` needs no ComfyUI models — only the live node registry. `sweep` needs the
node types to exist in the running install.

## Two rules that matter

1. **Load, don't create.** Do not build the workflow with `LiteGraph.createNode()` in a
   shared page: the frontend caches combo widget values *by widget name* across node
   types, so a node made after another one can silently inherit an unrelated value
   (e.g. `model`). `app.loadGraphData(workflow)` reads the saved `widgets_values` and is
   the path a real workflow takes. The oracle always uses the load path.
2. **`widgets_values` is a positional array with holes.** `serialize: false` widgets
   leave `null` holes and `control_after_generate` is an extra widget; indices shift.
   Compare by name in the prompt output, not by index.

## Fixtures

| path | what |
|---|---|
| `fixtures/000-roundtrip-default/` | a stock workflow + the frontend's expected prompt (`graphToPrompt`) |
| `fixtures/loadaudio/` | the one node type whose `serialize:false` hole sits before a serialized widget |
| `fixtures/sweep-inputs.json` | one default workflow per node type (1358 entries, 1.1 MB) |
| `fixtures/sweep-oracle.json` | `graphToPrompt().output` for each (load path) |
| `reports/sweep-report.json` | field-by-field diff vs comfy-cli (`convert_ui_to_api`) |

Sweep at ComfyUI 0.30.2 / frontend 1.47.12 against comfy-cli `0e3f6ea` (2026-12-13):
**1355 compared, 1290 identical, 65 differ, 4 not comparable.** The categories are in
[REPORT.md](REPORT.md).

## Tests

```bash
pytest -q
ruff check .
```
