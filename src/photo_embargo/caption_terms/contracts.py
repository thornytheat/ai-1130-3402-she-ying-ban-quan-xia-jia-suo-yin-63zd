from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    JsonValue,
    StrictInt,
    StrictStr,
    ValidationError,
    model_validator,
)


from typing_extensions import TypedDict


POLICY = "按图片说明文字构建去重词项，保留授权市场和版次供分市场过滤。"
STAGE = "caption_terms"


class ActivePhotosValueItem(TypedDict):
    caption: StrictStr
    key: StrictStr
    markets: list[JsonValue]
    rev: StrictInt


class CaptionTerms(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    active_photos: list[ActivePhotosValueItem]

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (
            len({row["key"] for row in self.active_photos}) == len(self.active_photos)
        ):
            raise ValueError("活跃图片键必须唯一")
        if not (
            all(r["rev"] > 0 and len(r["caption"]) <= 2000 for r in self.active_photos)
        ):
            raise ValueError("说明文字长度或授权版号超限")
        if not (
            all(
                len(set(image["markets"])) == len(image["markets"])
                for image in self.active_photos
            )
        ):
            raise ValueError("词典构建要求版权市场已去重")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> CaptionTerms:
    try:
        return CaptionTerms.model_validate(values)
    except ValidationError as error:
        issues = [
            dict(
                field=".".join(map(str, item["loc"])) or "business_data",
                kind=item["type"],
            )
            for item in error.errors(
                include_input=False, include_context=False, include_url=False
            )
        ]
        for item, issue in zip(error.errors(include_input=False), issues, strict=True):
            if not item["loc"]:
                issue["detail"] = item["msg"]
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = CaptionTerms.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
