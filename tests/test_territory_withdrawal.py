"""End-to-end checks that a territory-scoped withdrawal reaches the index."""

from copy import deepcopy

from photo_embargo.workflow import run


def base_case(market="local"):
    return {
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
                "minute": 20,
                "withdrawn": True,
                "caption": "",
                "markets": ["local"],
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
        "market": market,
        "required": ["river"],
        "generation": "2026-11-30T08",
    }


def stage(result, name):
    return next(entry for entry in result["stages"] if entry["stage"] == name)


def test_withdrawn_market_loses_the_photo_but_others_keep_it():
    local = run(base_case("local"))
    wire = run(base_case("wire"))

    local_index = stage(local, "territory_postings")["data"]
    wire_index = stage(wire, "territory_postings")["data"]

    assert "PT-18" in local_index["hidden"]
    assert "PT-18" in wire_index["market_keys"]
    assert {row["key"] for row in wire_index["postings"]} == {"PT-18", "PT-26"}


def test_delisting_every_market_removes_the_photo_from_all_indexes():
    case = base_case("local")
    case["notices"][1]["markets"] = ["local", "wire"]
    for market in ("local", "wire"):
        case["market"] = market
        result = run(deepcopy(case))
        rights = stage(result, "rights_revision")["data"]
        assert rights["withdrawn_photos"] == ["PT-18"]
        assert all(photo["key"] != "PT-18" for photo in rights["active_photos"])
        caption_keys = {
            row["key"] for row in stage(result, "caption_terms")["data"]["caption_rows"]
        }
        assert "PT-18" not in caption_keys
        index = stage(result, "territory_postings")["data"]
        assert "PT-18" not in index["market_keys"]
        assert all(row["key"] != "PT-18" for row in index["postings"])


def test_replaying_the_same_notice_adds_no_records(case):
    first = run(case)
    repeated = deepcopy(case)
    repeated["notices"].extend(deepcopy(case["notices"]))
    second = run(repeated)

    assert stage(first, "rights_revision")["data"] == stage(
        second, "rights_revision"
    )["data"]
    assert stage(first, "territory_postings")["data"] == stage(
        second, "territory_postings"
    )["data"]
    postings = stage(second, "territory_postings")["data"]["postings"]
    assert len({(row["term"], row["key"]) for row in postings}) == len(postings)
    assert first["result"] == second["result"]


def test_conflicting_same_revision_keeps_clean_markets_selling():
    case = base_case("wire")
    # Revision 2 says "withdraw" and "keep" for local; wire is untouched.
    case["notices"].extend(
        [
            {
                "key": "PT-18",
                "rev": 2,
                "minute": 25,
                "withdrawn": False,
                "caption": "River bridge at dawn",
                "markets": ["local"],
            }
        ]
    )
    result = run(case)
    rights = stage(result, "rights_revision")["data"]
    assert rights["disputed_photos"] == []
    assert {
        "key": "PT-18",
        "caption": "River bridge at dawn",
        "markets": ["wire"],
        "rev": 1,
    }.items() <= next(
        photo for photo in rights["active_photos"] if photo["key"] == "PT-18"
    ).items()
    wire_index = stage(result, "territory_postings")["data"]
    assert "PT-18" in wire_index["market_keys"]

    local = run(base_case("local") | {"notices": case["notices"]})
    local_index = stage(local, "territory_postings")["data"]
    assert "PT-18" in local_index["hidden"]
    assert all(row["key"] != "PT-18" for row in local_index["postings"])
    assert result["result"]["decision"] == "activate"


def test_total_same_revision_conflict_holds_the_asset_everywhere():
    case = base_case("local")
    case["notices"].extend(
        [
            {
                "key": "PT-18",
                "rev": 2,
                "minute": 25,
                "withdrawn": True,
                "caption": "",
                "markets": ["local", "wire"],
            },
            {
                "key": "PT-18",
                "rev": 2,
                "minute": 26,
                "withdrawn": False,
                "caption": "River bridge at dawn",
                "markets": ["local", "wire"],
            },
        ]
    )
    result = run(deepcopy(case))
    assert stage(result, "rights_revision")["data"]["disputed_photos"] == ["PT-18"]
    for market in ("local", "wire"):
        index = stage(run(deepcopy(case) | {"market": market}), "territory_postings")[
            "data"
        ]
        assert "PT-18" not in index["market_keys"]
        assert all(row["key"] != "PT-18" for row in index["postings"])
    assert result["result"]["decision"] == "hold"
