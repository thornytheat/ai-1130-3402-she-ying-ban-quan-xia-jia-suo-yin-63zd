from .contracts import ReleaseManifest


def calculate(request: ReleaseManifest) -> dict:
    postings = request.postings
    indexed_terms = request.indexed_terms
    required = request.required
    disputed_photos = request.disputed_photos
    generation = request.generation
    market = request.market
    missing = sorted(set(required) - set(indexed_terms))
    if disputed_photos:
        decision, reason = "hold", "copyright-dispute"
    elif missing:
        decision, reason = "hold", "required-search-coverage"
    else:
        decision, reason = "activate", "territory-index-verified"
    handoff = {
        "generation": generation,
        "market": market,
        "index": postings if decision == "activate" else [],
        "previous_readable": decision == "hold",
    }
    return {
        "decision": decision,
        "reason": reason,
        "missing": missing,
        "handoff": handoff,
    }


def make_release_manifest_receipt(request: ReleaseManifest, output: dict) -> dict:
    if not (
        (output["decision"] == "activate")
        == (not output["missing"] and not request.disputed_photos)
    ):
        raise ValueError("release_manifest 结果无法与业务输入对账")
    return {
        "missing_terms": len(output["missing"]),
        "posting_count": len(request.postings),
        "new_search_generation": request.generation,
        "existing_index_stays": output["handoff"]["previous_readable"],
        "absent_contract_words": output["missing"],
        "released_postings": len(output["handoff"]["index"]),
        "surviving_common_searches": sorted(
            set(request.required) & set(request.indexed_terms)
        ),
        "unresolved_disputes": sorted(request.disputed_photos),
    }
