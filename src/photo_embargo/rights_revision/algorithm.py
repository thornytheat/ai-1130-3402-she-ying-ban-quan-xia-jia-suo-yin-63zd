from collections import defaultdict

from .contracts import RightsRevision


def _licensed_markets(notices):
    """Markets that at least one active notice actually grants."""
    return {
        market
        for notice in notices
        if not notice["withdrawn"]
        for market in notice["markets"]
    }


def _notices_by_market(notices, licensed):
    """Bucket notices by the market whose fate they can decide.

    撤销公告只影响它点名的销售区。未点名任何销售区的撤销公告沿用旧式含义，
    视为撤回该图片当时已授权的全部销售区。点名但从未被授权的销售区不参与裁决。
    """
    by_market = defaultdict(list)
    for notice in notices:
        targets = (
            licensed
            if notice["withdrawn"] and not notice["markets"]
            else set(notice["markets"]) & licensed
        )
        for market in targets:
            by_market[market].append(notice)
    return by_market


def _latest_terms(notices):
    """Revision and the distinct keep/remove statements at that revision."""
    latest = max(notice["rev"] for notice in notices)
    terms = {
        (notice["withdrawn"], notice["caption"])
        for notice in notices
        if notice["rev"] == latest
    }
    return latest, terms


def _resolve_market(notices):
    """Resolve one market's fate: (active, rev, caption) or None on conflict."""
    latest, terms = _latest_terms(notices)
    if len(terms) > 1:
        return None
    withdrawn, caption = next(iter(terms))
    if withdrawn:
        return False, latest, caption
    return True, latest, caption


def calculate(request: RightsRevision) -> dict:
    eligible_notices = request.eligible_notices
    by_photo = defaultdict(list)
    for notice in eligible_notices:
        by_photo[notice["key"]].append(notice)
    active, withdrawn, disputed = [], [], []
    for photo, notices in sorted(by_photo.items()):
        licensed = _licensed_markets(notices)
        if not licensed:
            # The photo never grants a market anywhere: keep whole-photo
            # semantics so an unlicensed active asset is still searchable and
            # a same-revision contradiction still isolates the asset.
            latest, terms = _latest_terms(notices)
            if len(terms) > 1:
                disputed.append(photo)
            else:
                pulled, caption = next(iter(terms))
                if pulled:
                    withdrawn.append(photo)
                else:
                    active.append(
                        {
                            "key": photo,
                            "caption": caption,
                            "markets": [],
                            "rev": latest,
                        }
                    )
            continue
        by_market = _notices_by_market(notices, licensed)
        surviving, contested = [], []
        for market in sorted(by_market):
            outcome = _resolve_market(by_market[market])
            if outcome is None:
                contested.append(market)
            elif outcome[0]:
                surviving.append((market, outcome[1], outcome[2]))
        if surviving:
            # Settled markets keep selling under their latest authorization;
            # contested markets are simply absent, so nothing leaks there.
            revision = max(rev for _, rev, _ in surviving)
            caption = min(text for _, rev, text in surviving if rev == revision)
            active.append(
                {
                    "key": photo,
                    "caption": caption,
                    "markets": [market for market, _, _ in surviving],
                    "rev": revision,
                }
            )
        elif contested:
            # No market survives and at least one is unresolved: hold the asset
            # rather than guess between conflicting notices.
            disputed.append(photo)
        else:
            # Every licensed market was explicitly withdrawn: delist entirely.
            withdrawn.append(photo)
    return {
        "active_photos": active,
        "withdrawn_photos": withdrawn,
        "disputed_photos": disputed,
    }


def make_rights_revision_receipt(request: RightsRevision, output: dict) -> dict:
    photos = {r["key"] for r in request.eligible_notices}
    buckets = (
        [item["key"] for item in output["active_photos"]],
        output["withdrawn_photos"],
        output["disputed_photos"],
    )
    if not (
        len(set().union(*map(set, buckets))) == sum(map(len, buckets))
        and set().union(*buckets) == photos
    ):
        raise ValueError("rights_revision 结果无法与业务输入对账")
    return {
        "active": len(output["active_photos"]),
        "held": len(output["disputed_photos"]),
        "held_rights": output["disputed_photos"],
        "withdrawn_rights": output["withdrawn_photos"],
        "surviving_revision_by_photo": {
            item["key"]: item["rev"] for item in output["active_photos"]
        },
        "active_markets_by_photo": {
            item["key"]: sorted(item["markets"]) for item in output["active_photos"]
        },
        "markets_with_active_licenses": sorted(
            {market for item in output["active_photos"] for market in item["markets"]}
        ),
        "active_unlicensed_ids": [
            item["key"] for item in output["active_photos"] if not item["markets"]
        ],
        "latest_copyright_revision": max(
            (item["rev"] for item in request.eligible_notices), default=None
        ),
    }
