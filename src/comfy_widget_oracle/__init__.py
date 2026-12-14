"""comfy-widget-oracle: ground truth for ComfyUI workflow widget mapping."""

__version__ = "0.1.0"

from .cdp import CDP, Browser, find_browser
from .compare import MISSING, compare_outputs, convert_with_comfy_cli, normalize
from .oracle import build_inputs, prompt_for_workflow, schema_defaults, sweep

__all__ = [
    "Browser",
    "CDP",
    "MISSING",
    "build_inputs",
    "compare_outputs",
    "convert_with_comfy_cli",
    "find_browser",
    "normalize",
    "prompt_for_workflow",
    "schema_defaults",
    "sweep",
]
