# Sweep report — frontend `graphToPrompt()` vs comfy-cli `convert_ui_to_api()`

Environment: ComfyUI 0.30.2, `comfyui_frontend_package` 1.47.12, comfy-cli `0e3f6ea`
(main, 2026-12-13), Python 3.11. Node registry: 1359 node types with widgets.

Method: for each node type a one-node workflow was created in the live frontend with its
schema-default widget values, then `app.graph.clear(); await app.loadGraphData(workflow)`
and `await app.graphToPrompt()` recorded the oracle output. comfy-cli's
`convert_ui_to_api(workflow, object_info)` was then compared field by field (`class_type`
and `inputs`).

**Result: 1355 compared — 1290 identical, 65 differ. 4 not comparable** (`WebcamCapture`
throws at creation time; `Note`, `MarkdownNote`, `VHS_SelectLatest` produce an empty
prompt on the oracle side).

Raw diff: [`reports/sweep-report.json`](reports/sweep-report.json).

## Difference categories

Counts are *node types* (a type may appear in more than one category).

| n | field | frontend | comfy-cli | types (examples) |
|---|---|---|---|---|
| 11 | `background_color` | `#222222` | missing | BiRefNetRMBG, BodySegment, ClothesSegment, FaceSegment, RMBG, SAM2Segment, SAM3Segment, … |
| 8 | `Select to add Wildcard` | `"Select the Wildcard to add to the text"` | `"Select Wildcard 🟢 Full Cache"` | ToDetailerPipe(+SDXL), BasicPipeToDetailerPipe(+SDXL), EditDetailerPipe(+SDXL), ImpactWildcardProcessor/Encode |
| 6 | `viewport_state` | full JSON object | `""` | Preview3DAdvanced, PreviewGaussianSplat, PreviewPointCloud, Save3DAdvanced, SaveGaussianSplat, SavePointCloud |
| 3 | `seed` | `"randomize"` | `0` | ShuffleImageTextDataset, WanVideoPromptExtender(+Select) |
| 2+1 | `mults_float` / `floats_strength` / `strengths_float` / `cfgs_float` | missing | `-1` | ADE_* keyframe-from-list nodes, CreateHookKeyframesFromFloats |
| 2 | `preset` | `"all"` | `null` | SEGSLabelFilterDetailerHookProvider, ImpactSEGSLabelFilter |
| 2 | `mask-rect-area-canvas` | `null` | missing | MaskRectArea, MaskRectAreaAdvanced |
| 2+1+1 | upload buttons (`choose video/audio/folder to upload`) | missing | `"image"` | VHS_LoadVideo(FFmpeg), VHS_LoadAudioUpload, VHS_LoadImages |
| 2 | `audiopreview` | missing | `{"params":{"start_time":0,"duration":0}}` | VHS_LoadAudio, VHS_LoadAudioUpload |
| 2 | `per_batch` | `null` | `16` | VHS_VAEEncodeBatched, VHS_VAEDecodeBatched |
| 2 | `Show authorization` / `Show proxy` | `"authorization_hide"` / `"proxy_hide"` | missing | DeepTranslator*TextEncodeNode / TextNode |
| 2 | `Manual Trasnlate`, `text` | `"Manual Trasnlate"`, `""` | missing / `"Manual Trasnlate"` | GoogleTranslate* nodes (values shifted by one) |
| 1 | `<node>` | node present | **node missing entirely** | LoadImageOutput |
| 1 | `compare_view` | `{"__value__":["",""]}` | `null` | ImageCompare |
| 1 | `bboxes` | missing | `{"x":0,"y":0,"width":512,"height":512}` | CropByBBoxes |
| 1 | `<class_type>` | `LTXVAddGuide` | `AddLatentGuide` | AddLatentGuide |
| 1 | `index` / `option1` | `0` / `""` | missing | CustomCombo |
| 1 | `pick` | `"image"` | missing | ImpactSEGSPicker |
| 1 | `coordinates` / `points_store` | populated JSON strings | `"[]"` | LTXVSparseTrackEditor |
| 1 | `landmarks` | missing | `{"__value__":[]}` | LandmarksToImage |
| 1 | `PreviewTextNode_0` / `text` | `""` / missing | missing / `""` | PreviewTextNode |
| 1 | `HexToHueNode` / `HexToHueNode_box` | `"#00ff33"` / `""` | missing | HexToHueNode |
| 1 | pose/painter/IDE/Load3D buttons & canvas state | present | missing / `""` | PoseNode, PainterNode, IDENode, Load3D, Load3DAdvanced |
| 1 | `image` | `"Paint_1.png"` | `"example.png"` | PainterNode |
| 1 | `image` | `""` | missing | Preview3D, SaveGLB |

## Notes on the big ones

- **`background_color`** (11): the frontend emits the widget's default colour; comfy-cli
  drops it from the prompt. Same family: VHS `per_batch` (default 16 → frontend `null`).
- **`Select to add Wildcard`** (8): the frontend serializes the widget's *display* value
  (`Select Wildcard 🟢 Full Cache`) into `widgets_values`, but `graphToPrompt()` sends the
  schema value (`Select the Wildcard to add to the text`). comfy-cli reads the display
  value verbatim.
- **`viewport_state`** (6): 3D viewers store a big JSON blob in `widgets_values`; the
  frontend sends the object, comfy-cli sends `""`.
- **`LoadImageOutput`**: `convert_ui_to_api()` returns no node at all for this type.
- **`AddLatentGuide`**: frontend `class_type` is `LTXVAddGuide` — the node's UI name and
  its API class differ.
- Several VHS/Impact/DeepTranslator rows look like off-by-one shifts: comfy-cli puts the
  next widget's value in the previous slot (e.g. GoogleTranslate `text` receives
  `Manual Trasnlate`).

This report is a starting point for triage, not a validated list of comfy-cli bugs — some
diffs may be intentional (deprecated widgets, UI-only buttons). The harness and the
fixture let you re-run after each comfy-cli change.
