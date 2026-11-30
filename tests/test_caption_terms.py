from copy import deepcopy

import pytest

from photo_embargo.caption_terms.contracts import StageInputError
from photo_embargo.caption_terms.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "active_photos": [
        {
            "key": "PT-18",
            "caption": "River bridge at dawn",
            "markets": ["local", "wire"],
            "rev": 1,
        },
        {"key": "PT-26", "caption": "River market", "markets": ["wire"], "rev": 1},
    ]
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_caption_terms_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "caption_rows.0.terms") == ["at", "bridge", "dawn", "river"]
    assert value_at(data, "unsearchable") == []
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_normalize_caption_without_duplicate_posting(inputs):
    change = {
        "active_photos": [
            {
                "key": "X",
                "caption": "ＲＩＶＥＲ river 020",
                "markets": ["local"],
                "rev": 2,
            }
        ]
    }
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "caption_rows.0.terms") == ["river"]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_punctuation_only_is_unsearchable(inputs):
    change = {
        "active_photos": [
            {"key": "X", "caption": "...", "markets": ["local"], "rev": 2}
        ]
    }
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "caption_rows") == []
    assert value_at(data, "unsearchable") == ["X"]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_casefold_keeps_international_search(inputs):
    change = {
        "active_photos": [
            {"key": "X", "caption": "Straße STRASSE", "markets": ["wire"], "rev": 2}
        ]
    }
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "caption_rows.0.terms") == ["strasse"]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_active_photos_is_a_contract_failure(inputs):
    inputs.pop("active_photos")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "caption_terms"
    assert invalid.value.fields == [{"field": "active_photos", "kind": "missing"}]
    assert "active_photos" in schema()["required"]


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
