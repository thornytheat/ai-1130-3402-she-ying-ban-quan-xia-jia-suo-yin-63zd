from copy import deepcopy

import pytest

from photo_embargo.rights_revision.contracts import StageInputError
from photo_embargo.rights_revision.service import execute, inspect
from conftest import value_at


def notice(key, rev, minute, withdrawn=False, caption="", markets=None):
    return {
        "key": key,
        "rev": rev,
        "minute": minute,
        "withdrawn": withdrawn,
        "caption": caption,
        "markets": markets or [],
    }


def test_named_market_withdrawal_only_hides_that_market():
    """A withdrawal that names one market must not delist the photo elsewhere."""
    data = execute(
        {
            "eligible_notices": [
                notice("PT-18", 1, 10, caption="River bridge", markets=["local", "wire"]),
                notice("PT-18", 2, 20, withdrawn=True, markets=["local"]),
            ]
        }
    )
    assert value_at(data, "active_photos") == [
        {
            "key": "PT-18",
            "caption": "River bridge",
            "markets": ["wire"],
            "rev": 1,
        }
    ]
    assert value_at(data, "withdrawn_photos") == []
    assert value_at(data, "disputed_photos") == []


def test_withdrawal_of_every_named_market_delists_photo():
    data = execute(
        {
            "eligible_notices": [
                notice("PT-18", 1, 10, caption="River bridge", markets=["local", "wire"]),
                notice("PT-18", 2, 20, withdrawn=True, markets=["local", "wire"]),
            ]
        }
    )
    assert value_at(data, "active_photos") == []
    assert value_at(data, "withdrawn_photos") == ["PT-18"]


def test_unnamed_markets_keep_latest_authorization():
    """Names only foreign markets: local/wire stay licensed by the newest grant."""
    data = execute(
        {
            "eligible_notices": [
                notice("PT-18", 1, 10, caption="First", markets=["local"]),
                notice("PT-18", 2, 20, caption="Second", markets=["local", "wire"]),
                notice("PT-18", 3, 30, withdrawn=True, markets=["other"]),
            ]
        }
    )
    assert value_at(data, "active_photos") == [
        {
            "key": "PT-18",
            "caption": "Second",
            "markets": ["local", "wire"],
            "rev": 2,
        }
    ]
    assert value_at(data, "disputed_photos") == []


def test_legacy_unnamed_withdrawal_still_removes_the_whole_photo():
    """Old-style withdrawals carry no markets and keep whole-photo meaning."""
    data = execute(
        {
            "eligible_notices": [
                notice("PT-18", 1, 10, caption="River bridge", markets=["local", "wire"]),
                notice("PT-18", 2, 20, withdrawn=True),
            ]
        }
    )
    assert value_at(data, "active_photos") == []
    assert value_at(data, "withdrawn_photos") == ["PT-18"]


def test_same_revision_dispute_confined_to_the_contested_market():
    """A revision-2 dispute about local leaves the clean wire license intact."""
    data = execute(
        {
            "eligible_notices": [
                notice("PT-18", 1, 10, caption="River bridge", markets=["local", "wire"]),
                notice("PT-18", 2, 20, withdrawn=True, markets=["local"]),
                notice("PT-18", 2, 21, caption="River bridge", markets=["local"]),
            ]
        }
    )
    assert value_at(data, "active_photos") == [
        {
            "key": "PT-18",
            "caption": "River bridge",
            "markets": ["wire"],
            "rev": 1,
        }
    ]
    assert value_at(data, "disputed_photos") == []


def test_contested_market_never_leaks_while_settled_markets_sell():
    data = execute(
        {
            "eligible_notices": [
                notice("PT-18", 1, 10, caption="River bridge", markets=["local", "wire"]),
                notice("PT-18", 2, 20, withdrawn=True, markets=["wire"]),
                notice("PT-18", 2, 21, caption="River bridge", markets=["wire"]),
            ]
        }
    )
    assert value_at(data, "active_photos")[0]["markets"] == ["local"]
    assert value_at(data, "disputed_photos") == []


def test_dispute_with_no_clean_market_holds_the_whole_asset():
    data = execute(
        {
            "eligible_notices": [
                notice("PT-18", 1, 10, caption="River bridge", markets=["local"]),
                notice("PT-18", 2, 20, withdrawn=True, markets=["local"]),
                notice("PT-18", 2, 21, caption="River bridge", markets=["local"]),
            ]
        }
    )
    assert value_at(data, "active_photos") == []
    assert value_at(data, "disputed_photos") == ["PT-18"]
    assert value_at(data, "withdrawn_photos") == []


def test_replaying_the_same_notice_is_idempotent_per_market():
    change = {
        "eligible_notices": [
            notice("X", 1, 3, caption="River", markets=["wire", "local"]),
            notice("X", 1, 4, caption="River", markets=["local", "wire"]),
            notice("X", 2, 5, withdrawn=True, markets=["local"]),
            notice("X", 2, 6, withdrawn=True, markets=["local"]),
        ]
    }
    first = execute({"eligible_notices": deepcopy(change["eligible_notices"])})
    second = execute({"eligible_notices": deepcopy(change["eligible_notices"])})
    assert first == second
    assert value_at(first, "active_photos") == [
        {"key": "X", "caption": "River", "markets": ["wire"], "rev": 1}
    ]
    assert value_at(first, "withdrawn_photos") == []
    assert value_at(first, "disputed_photos") == []


def test_receipt_reports_active_markets_per_photo():
    recorded = inspect(
        {
            "eligible_notices": [
                notice("PT-18", 1, 10, caption="River bridge", markets=["local", "wire"]),
                notice("PT-18", 2, 20, withdrawn=True, markets=["local"]),
            ]
        }
    )
    assert recorded["observations"]["active_markets_by_photo"] == {"PT-18": ["wire"]}
    assert recorded["observations"]["markets_with_active_licenses"] == ["wire"]


def test_missing_eligible_notices_is_still_a_contract_failure():
    with pytest.raises(StageInputError) as invalid:
        execute({})
    assert invalid.value.fields == [{"field": "eligible_notices", "kind": "missing"}]
