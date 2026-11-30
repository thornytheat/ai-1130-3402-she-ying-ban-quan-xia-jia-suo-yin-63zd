from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    StrictInt,
    StrictStr,
    ValidationError,
    model_validator,
)


from typing_extensions import TypedDict


POLICY = "只有没有争议且覆盖业务常用词的代际才能切换目录。"
STAGE = "release_manifest"


class PostingsValueItem(TypedDict):
    key: StrictStr
    rev: StrictInt
    term: StrictStr


class ReleaseManifest(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    postings: list[PostingsValueItem]
    indexed_terms: list[StrictStr]
    required: list[StrictStr]
    disputed_photos: list[StrictStr]
    generation: StrictStr
    market: StrictStr

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (
            bool(self.generation.strip())
            and len(set(self.required)) == len(self.required)
        ):
            raise ValueError("代际标识不能为空，要求词不得重复")
        if not (all(r["term"] in self.indexed_terms for r in self.postings)):
            raise ValueError("下发词项须已登记于地域词典")
        if not (
            len({(r["term"], r["key"]) for r in self.postings}) == len(self.postings)
        ):
            raise ValueError("同图片与词项组合只可登记一次")
        if not (all(term.casefold() == term for term in self.required)):
            raise ValueError("发布校验使用规范化检索词")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> ReleaseManifest:
    try:
        return ReleaseManifest.model_validate(values)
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
    model = ReleaseManifest.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
