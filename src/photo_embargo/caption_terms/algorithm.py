from .contracts import CaptionTerms
import re
import unicodedata


def calculate(request: CaptionTerms) -> dict:
    active_photos = request.active_photos
    caption_rows, unsearchable = [], []
    for photo in active_photos:
        text = unicodedata.normalize("NFKC", photo["caption"]).casefold()
        terms = sorted(set(re.findall(r"[^\W_]+", text)))
        terms = [token for token in terms if len(token) > 1 and not token.isdecimal()]
        if terms:
            caption_rows.append(
                {
                    "key": photo["key"],
                    "terms": terms,
                    "markets": photo["markets"],
                    "rev": photo["rev"],
                }
            )
        else:
            unsearchable.append(photo["key"])
    return {
        "caption_rows": sorted(caption_rows, key=lambda c: c["key"]),
        "unsearchable": sorted(unsearchable),
    }


def make_caption_terms_receipt(request: CaptionTerms, output: dict) -> dict:
    if not (
        len(output["caption_rows"]) + len(output["unsearchable"])
        == len(request.active_photos)
    ):
        raise ValueError("caption_terms 结果无法与业务输入对账")
    return {
        "searchable": len(output["caption_rows"]),
        "blank": len(output["unsearchable"]),
        "caption_tokens_total": sum(
            len(row["terms"]) for row in output["caption_rows"]
        ),
        "caption_coverage": sorted(
            {token for row in output["caption_rows"] for token in row["terms"]}
        ),
        "keywords_per_picture": {
            r["key"]: len(r["terms"]) for r in output["caption_rows"]
        },
        "blank_caption_ids": output["unsearchable"],
        "longest_caption": max(
            (len(x["caption"]) for x in request.active_photos), default=0
        ),
        "searchable_markets": sorted(
            {market for row in output["caption_rows"] for market in row["markets"]}
        ),
    }
