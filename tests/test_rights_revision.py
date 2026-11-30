from copy import deepcopy

import pytest

from photo_embargo.rights_revision.contracts import StageInputError
from photo_embargo.rights_revision.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "eligible_notices": [
        {
            "caption": "River bridge at dawn",
            "key": "PT-18",
            "markets": ["local", "wire"],
            "minute": 10,
            "rev": 1,
            "withdrawn": False,
        },
        {
            "caption": "River market",
            "key": "PT-26",
            "markets": ["wire"],
            "minute": 11,
            "rev": 1,
            "withdrawn": False,
        },
    ]
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_rights_revision_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "active_photos.0.rev") == 1
    assert value_at(data, "withdrawn_photos") == []
    assert value_at(data, "disputed_photos") == []
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_delayed_old_revision_cannot_restore_rights(inputs):
    change = {
        "eligible_notices": [
            {
                "key": "PT-18",
                "rev": 2,
                "minute": 10,
                "withdrawn": True,
                "caption": "",
                "markets": [],
            },
            {
                "key": "PT-18",
                "rev": 1,
                "minute": 20,
                "withdrawn": False,
                "caption": "River",
                "markets": ["local"],
            },
        ]
    }
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "active_photos") == []
    assert value_at(data, "withdrawn_photos") == ["PT-18"]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_same_revision_dispute_hides_asset(inputs):
    change = {
        "eligible_notices": [
            {
                "key": "PT-18",
                "rev": 1,
                "minute": 10,
                "withdrawn": True,
                "caption": "",
                "markets": [],
            },
            {
                "key": "PT-18",
                "rev": 1,
                "minute": 20,
                "withdrawn": False,
                "caption": "River",
                "markets": ["local"],
            },
        ]
    }
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "disputed_photos") == ["PT-18"]
    assert value_at(data, "active_photos") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_exact_reprint_is_idempotent(inputs):
    change = {
        "eligible_notices": [
            {
                "key": "X",
                "rev": 1,
                "minute": 3,
                "withdrawn": False,
                "caption": "River",
                "markets": ["wire", "local"],
            },
            {
                "key": "X",
                "rev": 1,
                "minute": 4,
                "withdrawn": False,
                "caption": "River",
                "markets": ["local", "wire"],
            },
        ]
    }
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "active_photos.0.markets") == ["local", "wire"]
    assert value_at(data, "disputed_photos") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_eligible_notices_is_a_contract_failure(inputs):
    inputs.pop("eligible_notices")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "rights_revision"
    assert invalid.value.fields == [{"field": "eligible_notices", "kind": "missing"}]
    assert "eligible_notices" in schema()["required"]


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
