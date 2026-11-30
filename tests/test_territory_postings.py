from copy import deepcopy

import pytest

from photo_embargo.territory_postings.contracts import StageInputError
from photo_embargo.territory_postings.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "caption_rows": [
        {
            "key": "PT-18",
            "terms": ["at", "bridge", "dawn", "river"],
            "markets": ["local", "wire"],
            "rev": 1,
        },
        {"key": "PT-26", "terms": ["market", "river"], "markets": ["wire"], "rev": 1},
    ],
    "market": "local",
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_territory_postings_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "hidden") == ["PT-26"]
    assert value_at(data, "market_keys") == ["PT-18"]
    assert value_at(data, "postings.1.term") == "bridge"
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_term_search_cannot_leak_excluded_market(inputs):
    change = {"market": "none"}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "postings") == []
    assert value_at(data, "hidden") == ["PT-18", "PT-26"]
    assert value_at(data, "indexed_terms") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_wire_sees_its_own_two_photos(inputs):
    change = {"market": "wire"}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "hidden") == []
    assert value_at(data, "market_keys") == ["PT-18", "PT-26"]
    assert value_at(data, "indexed_terms") == [
        "at",
        "bridge",
        "dawn",
        "market",
        "river",
    ]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_empty_batch_has_empty_vocabulary(inputs):
    change = {"caption_rows": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "hidden") == []
    assert value_at(data, "postings") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_caption_rows_is_a_contract_failure(inputs):
    inputs.pop("caption_rows")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "territory_postings"
    assert invalid.value.fields == [{"field": "caption_rows", "kind": "missing"}]
    assert "caption_rows" in schema()["required"]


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
