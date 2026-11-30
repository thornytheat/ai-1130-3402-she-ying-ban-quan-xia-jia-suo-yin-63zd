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


POLICY = "先应用销售区授权，再为该销售区写去重倒排记录。"
STAGE = "territory_postings"


class CaptionRowsValueItem(TypedDict):
    key: StrictStr
    markets: list[JsonValue]
    rev: StrictInt
    terms: list[JsonValue]


class TerritoryPostings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    caption_rows: list[CaptionRowsValueItem]
    market: StrictStr

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (bool(self.market.strip())):
            raise ValueError("请输入有效的销售区")
        if not (
            all(row["terms"] == sorted(set(row["terms"])) for row in self.caption_rows)
        ):
            raise ValueError("构建倒排前应按词项去重")
        if not (all(row["rev"] > 0 for row in self.caption_rows)):
            raise ValueError("词项须引用有效版权版号")
        if not (
            all(term.strip() for row in self.caption_rows for term in row["terms"])
        ):
            raise ValueError("空检索词不得写入区域倒排")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> TerritoryPostings:
    try:
        return TerritoryPostings.model_validate(values)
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
    model = TerritoryPostings.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
