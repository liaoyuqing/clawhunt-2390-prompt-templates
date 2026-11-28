"""YAML 头部解析：严格白名单、类型校验、命名正则。"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Iterable

import yaml

from .errors import FrontmatterError

TEMPLATE_ID_RE = re.compile(r"^[a-z][a-z0-9_]{2,40}$")
VARIABLE_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,40}$")
PARTIAL_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{1,40}$")

# 头部允许出现的键，白名单之外一律报错（不许静默忽略拼错的字段）。
REQUIRED_HEADER_KEYS = ("template_id", "version", "feature_code", "variables")
OPTIONAL_HEADER_KEYS = ("schema_id", "partials")
ALLOWED_HEADER_KEYS = REQUIRED_HEADER_KEYS + OPTIONAL_HEADER_KEYS

VARIABLE_TYPES = ("string", "number", "boolean", "list_string")
VARIABLE_KEYS = ("name", "type", "required", "max_len")
REQUIRED_VARIABLE_KEYS = ("name", "type")


@dataclass(frozen=True)
class VariableSpec:
    """一个变量的声明：名字、类型、是否必填、字符串上限。"""

    name: str
    type: str
    required: bool = False
    max_len: int | None = None


@dataclass(frozen=True)
class TemplateHeader:
    """解析后的 YAML 头部。"""

    template_id: str
    version: int
    feature_code: str
    schema_id: str | None = None
    variables: tuple[VariableSpec, ...] = ()
    partials: tuple[str, ...] = ()

    @property
    def variable_names(self) -> tuple[str, ...]:
        return tuple(v.name for v in self.variables)

    def spec_for(self, name: str) -> VariableSpec | None:
        for spec in self.variables:
            if spec.name == name:
                return spec
        return None

    def required_names(self) -> tuple[str, ...]:
        return tuple(v.name for v in self.variables if v.required)


def split_front_matter(source: str) -> tuple[str, str]:
    """把文件切成 (YAML 头部文本, 正文)；没有头部或没有闭合标记都报错。"""
    text = source.lstrip("\ufeff")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise FrontmatterError("file must start with a --- delimited YAML front matter block")
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            header = "\n".join(lines[1:idx])
            body = "\n".join(lines[idx + 1:])
            return header, body
    raise FrontmatterError("front matter block is never closed by a second --- line")


def _reject_unknown_keys(mapping: dict[str, Any], allowed: Iterable[str], where: str) -> None:
    unknown = [key for key in mapping if key not in tuple(allowed)]
    if unknown:
        raise FrontmatterError(
            f"{where}: unknown key(s) " + ", ".join(sorted(str(k) for k in unknown))
            + "; allowed: " + ", ".join(tuple(allowed)),
        )


def _parse_variable(raw: Any, index: int) -> VariableSpec:
    if not isinstance(raw, dict):
        raise FrontmatterError(f"variables[{index}] must be a mapping with name/type/required/max_len")
    _reject_unknown_keys(raw, VARIABLE_KEYS, f"variables[{index}]")
    for key in REQUIRED_VARIABLE_KEYS:
        if key not in raw:
            raise FrontmatterError(f"variables[{index}] is missing required key {key!r}")

    name = raw["name"]
    if not isinstance(name, str) or not VARIABLE_NAME_RE.match(name):
        raise FrontmatterError(
            f"variables[{index}].name {name!r} must match {VARIABLE_NAME_RE.pattern}"
        )
    vtype = raw["type"]
    if vtype not in VARIABLE_TYPES:
        raise FrontmatterError(
            f"variables[{index}].type {vtype!r} must be one of " + ", ".join(VARIABLE_TYPES)
        )

    required = raw.get("required", False)
    if not isinstance(required, bool):
        raise FrontmatterError(f"variables[{index}].required must be a boolean, got {type(required).__name__}")

    max_len = raw.get("max_len")
    if max_len is not None:
        if vtype != "string":
            raise FrontmatterError(
                f"variables[{index}].max_len is only meaningful for type string, not {vtype!r}"
            )
        if not isinstance(max_len, int) or isinstance(max_len, bool) or max_len <= 0:
            raise FrontmatterError(f"variables[{index}].max_len must be a positive integer, got {max_len!r}")
    return VariableSpec(name=name, type=vtype, required=required, max_len=max_len)


def parse_header(source: str) -> TemplateHeader:
    """把整份模板文件解析成 TemplateHeader（不含四项语义校验）。"""
    header_text, _ = split_front_matter(source)
    try:
        raw = yaml.safe_load(header_text)
    except yaml.YAMLError as exc:  # 头部不是合法 YAML
        raise FrontmatterError(f"front matter is not valid YAML: {exc}") from exc
    if raw is None:
        raise FrontmatterError("front matter is empty")
    if not isinstance(raw, dict):
        raise FrontmatterError("front matter must be a YAML mapping")

    _reject_unknown_keys(raw, ALLOWED_HEADER_KEYS, "front matter")
    missing = [key for key in REQUIRED_HEADER_KEYS if key not in raw]
    if missing:
        raise FrontmatterError("front matter is missing required key(s) " + ", ".join(missing))

    template_id = raw["template_id"]
    if not isinstance(template_id, str) or not TEMPLATE_ID_RE.match(template_id):
        raise FrontmatterError(
            f"template_id {template_id!r} must match {TEMPLATE_ID_RE.pattern}"
        )

    version = raw["version"]
    if not isinstance(version, int) or isinstance(version, bool) or version <= 0:
        raise FrontmatterError(f"version must be a positive integer, got {version!r}")

    feature_code = raw["feature_code"]
    if not isinstance(feature_code, str) or not feature_code:
        raise FrontmatterError(f"feature_code must be a non-empty string, got {feature_code!r}")
    schema_id = raw.get("schema_id")
    if schema_id is not None and not isinstance(schema_id, str):
        raise FrontmatterError(f"schema_id must be a string or null, got {type(schema_id).__name__}")

    raw_variables = raw["variables"]
    if raw_variables is None:
        raw_variables = []
    if not isinstance(raw_variables, list):
        raise FrontmatterError("variables must be a list")
    variables = tuple(_parse_variable(item, i) for i, item in enumerate(raw_variables))
    names = [v.name for v in variables]
    duplicates = sorted({n for n in names if names.count(n) > 1})
    if duplicates:
        raise FrontmatterError("duplicate variable name(s) " + ", ".join(duplicates))

    raw_partials = raw.get("partials") or []
    if not isinstance(raw_partials, list):
        raise FrontmatterError("partials must be a list of partial names")
    partials: list[str] = []
    for i, item in enumerate(raw_partials):
        if not isinstance(item, str) or not PARTIAL_NAME_RE.match(item):
            raise FrontmatterError(f"partials[{i}] {item!r} is not a valid partial name")
        partials.append(item)
    if len(set(partials)) != len(partials):
        raise FrontmatterError("partials contains duplicate entries")

    return TemplateHeader(
        template_id=template_id,
        version=version,
        feature_code=feature_code,
        schema_id=schema_id,
        variables=variables,
        partials=tuple(partials),
    )
