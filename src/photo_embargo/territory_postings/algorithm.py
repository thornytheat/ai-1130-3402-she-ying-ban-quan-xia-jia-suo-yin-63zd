from .contracts import TerritoryPostings
from collections import defaultdict


def calculate(request: TerritoryPostings) -> dict:
    caption_rows = request.caption_rows
    market = request.market
    by_term = defaultdict(dict)
    visibility = {}
    for row in sorted(caption_rows, key=lambda c: c["key"]):
        key, allowed = row["key"], market in row["markets"]
        if key in visibility:
            raise ValueError("同一图片进入倒排构建两次")
        visibility[key] = allowed
        if not allowed:
            continue
        for term in row["terms"]:
            by_term[term][key] = row["rev"]
    postings = [
        {"term": term, "key": key, "rev": rev}
        for term, mapped in sorted(by_term.items())
        for key, rev in sorted(mapped.items())
    ]
    return {
        "postings": postings,
        "hidden": sorted(k for k, v in visibility.items() if not v),
        "market_keys": sorted(k for k, v in visibility.items() if v),
        "indexed_terms": sorted(by_term),
    }


def make_territory_postings_receipt(request: TerritoryPostings, output: dict) -> dict:
    if not (all(post["key"] not in output["hidden"] for post in output["postings"])):
        raise ValueError("territory_postings 结果无法与业务输入对账")
    return {
        "visible_keys": output["market_keys"],
        "term_coverage": output["indexed_terms"],
        "market_under_review": request.market,
        "hidden_images": output["hidden"],
        "posting_coverage": {
            token: sum(row["term"] == token for row in output["postings"])
            for token in output["indexed_terms"]
        },
        "searchable_asset_total": len(output["market_keys"]),
        "market_latest_revision": max(
            (row["rev"] for row in output["postings"]), default=None
        ),
        "licensed_source_terms": sum(
            len(r["terms"])
            for r in request.caption_rows
            if request.market in r["markets"]
        ),
    }
