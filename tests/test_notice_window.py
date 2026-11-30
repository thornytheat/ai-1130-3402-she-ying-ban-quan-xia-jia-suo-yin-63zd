from copy import deepcopy

import pytest

from photo_embargo.notice_window.contracts import StageInputError
from photo_embargo.notice_window.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "cutoff": 70,
    "notices": [
        {
            "key": "PT-18",
            "rev": 1,
            "minute": 10,
            "withdrawn": False,
            "caption": "River bridge at dawn",
            "markets": ["local", "wire"],
        },
        {
            "key": "PT-18",
            "rev": 2,
            "minute": 80,
            "withdrawn": True,
            "caption": "",
            "markets": [],
        },
        {
            "key": "PT-26",
            "rev": 1,
            "minute": 11,
            "withdrawn": False,
            "caption": "River market",
            "markets": ["wire"],
        },
    ],
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_notice_window_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "eligible_notices.0.key") == "PT-18"
    assert value_at(data, "future_notices") == [["PT-18", 2]]
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_right_at_watermark_counts(inputs):
    change = {"cutoff": 80}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "future_notices") == []
    assert value_at(data, "eligible_notices.1.rev") == 2
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_all_notices_after_snapshot(inputs):
    change = {"cutoff": 1}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "eligible_notices") == []
    assert value_at(data, "future_notices") == [
        ["PT-18", 1],
        ["PT-18", 2],
        ["PT-26", 1],
    ]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_empty_export_has_no_schedule(inputs):
    change = {"notices": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "eligible_notices") == []
    assert value_at(data, "future_notices") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_cutoff_is_a_contract_failure(inputs):
    inputs.pop("cutoff")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "notice_window"
    assert invalid.value.fields == [{"field": "cutoff", "kind": "missing"}]
    assert "cutoff" in schema()["required"]


def test_reinspection_preserves_the_original_document(inputs):
    original = deepcopy(inputs)
    first = inspect(inputs)
    reordered = dict(reversed(tuple(inputs.items())))
    second = inspect({**reordered, "unrelated_document_reference": "R-extern"})
    assert first == second
    assert inputs == original
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64


def test_result_edits_do_not_contaminate_a_second_review(inputs):
    prior = inspect(inputs)
    expected = deepcopy(prior)
    prior["data"].clear()
    prior["observations"].clear()
    assert inspect(inputs) == expected
    assert set(expected["inputs"]) == inputs.keys()
