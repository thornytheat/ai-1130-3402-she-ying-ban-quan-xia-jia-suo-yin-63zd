from .contracts import NoticeWindow


def calculate(request: NoticeWindow) -> dict:
    cutoff = request.cutoff
    notices = request.notices
    visible, future = [], []
    for record in notices:
        if record["minute"] <= cutoff:
            visible.append(record)
        else:
            future.append([record["key"], record["rev"]])
    visible.sort(key=lambda x: (x["key"], x["rev"], x["minute"]))
    return {"eligible_notices": visible, "future_notices": sorted(future)}


def make_notice_window_receipt(request: NoticeWindow, output: dict) -> dict:
    if not (
        len(output["eligible_notices"]) + len(output["future_notices"])
        == len(request.notices)
    ):
        raise ValueError("notice_window 结果无法与业务输入对账")
    return {
        "visible": len(output["eligible_notices"]),
        "scheduled": len(output["future_notices"]),
        "licenses_cutoff": request.cutoff,
        "future_version_count": len(output["future_notices"]),
        "next_notice_at": min(
            (n["minute"] for n in request.notices if n["minute"] > request.cutoff),
            default=None,
        ),
        "included_notice_latest": max(
            (n["minute"] for n in output["eligible_notices"]), default=None
        ),
        "visible_tombstones": [
            n["key"] for n in output["eligible_notices"] if n["withdrawn"]
        ],
        "distinct_photo_notices": len({n["key"] for n in request.notices}),
    }
