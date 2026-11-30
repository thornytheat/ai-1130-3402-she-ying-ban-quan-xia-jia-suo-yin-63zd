from copy import deepcopy

import pytest

from photo_embargo.release_manifest.contracts import StageInputError
from photo_embargo.release_manifest.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "postings": [
        {"term": "at", "key": "PT-18", "rev": 1},
        {"term": "bridge", "key": "PT-18", "rev": 1},
        {"term": "dawn", "key": "PT-18", "rev": 1},
        {"term": "river", "key": "PT-18", "rev": 1},
    ],
    "indexed_terms": ["at", "bridge", "dawn", "river"],
    "required": ["bridge"],
    "disputed_photos": [],
    "generation": "2026-11-30T08",
    "market": "local",
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_release_manifest_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "decision") == "activate"
    assert value_at(data, "handoff.market") == "local"
    assert value_at(data, "handoff.previous_readable") == False
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_unresolved_revision_blocks_activation(inputs):
    change = {"disputed_photos": ["PT-26"]}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "decision") == "hold"
    assert value_at(data, "reason") == "copyright-dispute"
    assert value_at(data, "handoff.index") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_required_terms_are_a_release_gate(inputs):
    change = {"required": ["market"]}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "decision") == "hold"
    assert value_at(data, "missing") == ["market"]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_explicit_no_required_terms_is_valid(inputs):
    change = {"required": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "decision") == "activate"
    assert value_at(data, "missing") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_postings_is_a_contract_failure(inputs):
    inputs.pop("postings")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "release_manifest"
    assert invalid.value.fields == [{"field": "postings", "kind": "missing"}]
    assert "postings" in schema()["required"]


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
