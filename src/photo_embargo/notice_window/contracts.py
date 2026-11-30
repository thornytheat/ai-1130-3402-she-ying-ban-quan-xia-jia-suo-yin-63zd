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


POLICY = "按公告可见时点截取发布输入并分离未来版本。"
STAGE = "notice_window"


class NoticesValueItem(TypedDict):
    caption: StrictStr
    key: StrictStr
    markets: list[JsonValue]
    minute: StrictInt
    rev: StrictInt
    withdrawn: StrictBool


class NoticeWindow(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    cutoff: StrictInt
    notices: list[NoticesValueItem]

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (
            self.cutoff >= 0
            and all(a["rev"] > 0 and a["minute"] >= 0 for a in self.notices)
        ):
            raise ValueError("公告时间或版次非法")
        if not (
            all(r["key"].strip() and len(r["markets"]) <= 30 for r in self.notices)
        ):
            raise ValueError("图片编号不能为空且市场数超限")
        if not (
            all(r["withdrawn"] or bool(r["caption"].strip()) for r in self.notices)
        ):
            raise ValueError("有效公告须有图片说明")
        if not (
            all(
                all(market.strip() for market in notice["markets"])
                for notice in self.notices
            )
        ):
            raise ValueError("版权授权市场不能包含空值")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> NoticeWindow:
    try:
        return NoticeWindow.model_validate(values)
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
    model = NoticeWindow.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
