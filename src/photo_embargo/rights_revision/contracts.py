from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    JsonValue,
    StrictBool,
    StrictInt,
    StrictStr,
    ValidationError,
    model_validator,
)


from typing_extensions import TypedDict


POLICY = "版权按版次决定；撤销公告只影响其点名的销售区，同版次冲突只冻结争议区，弃权区仍按最新授权保留。"
STAGE = "rights_revision"


class EligibleNoticesValueItem(TypedDict):
    caption: StrictStr
    key: StrictStr
    markets: list[JsonValue]
    minute: StrictInt
    rev: StrictInt
    withdrawn: StrictBool


class RightsRevision(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    eligible_notices: list[EligibleNoticesValueItem]

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (all(row["key"] for row in self.eligible_notices)):
            raise ValueError("图片编号必填")
        if not (all(r["rev"] > 0 for r in self.eligible_notices)):
            raise ValueError("授权版次须为正")
        if not (all(n["minute"] >= 0 for n in self.eligible_notices)):
            raise ValueError("生效许可必须携带非负的公告时间")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> RightsRevision:
    try:
        return RightsRevision.model_validate(values)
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
    model = RightsRevision.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
