from comfy_widget_oracle.compare import compare_outputs, normalize
from comfy_widget_oracle.oracle import schema_defaults


def test_normalize_drops_meta_and_sorts_inputs():
    out = normalize({"1": {"class_type": "T", "inputs": {"b": 2, "a": 1}, "_meta": {"title": "x"}}})
    assert out == {"1": {"class_type": "T", "inputs": {"a": 1, "b": 2}}}


def test_missing_field_is_reported_on_both_sides():
    diffs = compare_outputs(
        {"1": {"class_type": "T", "inputs": {"a": 1}}},
        {"1": {"class_type": "T", "inputs": {"b": 2}}},
    )
    assert {"node": "1", "field": "a", "expected": 1, "actual": "<missing>"} in diffs
    assert {"node": "1", "field": "b", "expected": "<missing>", "actual": 2} in diffs


def test_none_value_is_not_a_missing_field():
    diffs = compare_outputs(
        {"1": {"class_type": "T", "inputs": {"a": None}}},
        {"1": {"class_type": "T", "inputs": {"a": None}}},
    )
    assert diffs == []


def test_node_missing_and_class_type_mismatch():
    missing = compare_outputs({"1": {"class_type": "T", "inputs": {}}}, {})
    assert missing[0]["field"] == "<node>"
    renamed = compare_outputs(
        {"1": {"class_type": "LTXVAddGuide", "inputs": {}}},
        {"1": {"class_type": "AddLatentGuide", "inputs": {}}},
    )
    assert renamed == [
        {"node": "1", "field": "<class_type>", "expected": "LTXVAddGuide", "actual": "AddLatentGuide"}
    ]


def test_schema_defaults_combo_and_dynamic_combo():
    info = {
        "T": {
            "input": {
                "required": {
                    "m": ["MODEL"],
                    "pick": [["first", "second"]],
                    "dyn": [
                        "COMFY_DYNAMICCOMBO_V3",
                        {
                            "options": [
                                {
                                    "key": "k1",
                                    "inputs": {"required": {"sub": ["INT", {"default": 3}]}},
                                }
                            ]
                        },
                    ],
                }
            }
        }
    }
    assert schema_defaults(info) == {"T": {"pick": "first", "dyn": "k1", "dyn.sub": 3}}
