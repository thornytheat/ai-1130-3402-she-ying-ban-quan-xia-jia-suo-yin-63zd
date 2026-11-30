from .workflow import run


def compare(original: dict, amendment: dict) -> dict:
    baseline, revised = run(original), run(amendment)
    entries = []
    for prior, update in zip(baseline["stages"], revised["stages"], strict=True):
        if prior["output_sha256"] != update["output_sha256"]:
            entries.append(
                {
                    "stage": prior["stage"],
                    "before": prior["data"],
                    "after": update["data"],
                }
            )
    before, after = baseline["result"], revised["result"]
    return dict(
        before=before,
        after=after,
        changes=entries,
        first_changed_stage=entries[0]["stage"] if entries else None,
        decisions_differ=before["decision"] != after["decision"],
        action=business_action(before, after),
    )


def business_action(before, after):
    previous, proposed = before["handoff"], after["handoff"]
    if proposed["previous_readable"]:
        return {
            "task": "retain-live-index",
            "do_not_load": proposed["generation"],
            "market": proposed["market"],
            "lexicon_gaps": after["missing"],
            "copyright_hold": after["reason"] == "copyright-dispute",
        }
    live = proposed["index"]
    return {
        "task": "deploy-index",
        "market": proposed["market"],
        "activate": proposed["generation"],
        "postings": len(live),
        "replace_working_manifest": before["decision"] == "activate"
        and previous != proposed,
    }
