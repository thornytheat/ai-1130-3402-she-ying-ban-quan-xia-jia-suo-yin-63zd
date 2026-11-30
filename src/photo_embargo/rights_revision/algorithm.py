from .contracts import RightsRevision
from collections import defaultdict


def calculate(request: RightsRevision) -> dict:
    eligible_notices = request.eligible_notices
    by_photo = defaultdict(list)
    for notice in eligible_notices:
        by_photo[notice["key"]].append(notice)
    active, withdrawn, disputed = [], [], []
    for photo, revisions in sorted(by_photo.items()):
        latest = max(revision["rev"] for revision in revisions)
        chosen = [r for r in revisions if r["rev"] == latest]
        terms = {
            (r["withdrawn"], r["caption"], tuple(sorted(set(r["markets"]))))
            for r in chosen
        }
        if len(terms) > 1:
            disputed.append(photo)
            continue
        pulled, caption, districts = terms.pop()
        if pulled:
            withdrawn.append(photo)
        else:
            active.append(
                {
                    "key": photo,
                    "caption": caption,
                    "markets": list(districts),
                    "rev": latest,
                }
            )
    return {
        "active_photos": active,
        "withdrawn_photos": withdrawn,
        "disputed_photos": disputed,
    }


def make_rights_revision_receipt(request: RightsRevision, output: dict) -> dict:
    if not (
        len(output["active_photos"])
        + len(output["withdrawn_photos"])
        + len(output["disputed_photos"])
        == len({r["key"] for r in request.eligible_notices})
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
