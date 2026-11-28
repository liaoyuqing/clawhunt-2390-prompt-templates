"""用户输入的隔离包裹：<<<INPUT 名称>>> ... <<<END>>> 分隔块与 max_len 截断。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

from .errors import MissingVariableError, UnexpectedVariableError
from .frontmatter import TemplateHeader, VariableSpec

INPUT_OPEN = "<<<INPUT {name}>>>"
INPUT_CLOSE = "<<<END>>>"


@dataclass(frozen=True)
class Truncation:
    """一次被 max_len 截断的记录（长度都是字符数，不是字节数）。"""

    name: str
    original_len: int
    applied_max_len: int


@dataclass
class WrappedInputs:
    """包裹后的变量值 + 可能的值类型转换 + 截断记录。"""

    values: dict[str, Any] = field(default_factory=dict)
    truncations: list[Truncation] = field(default_factory=list)


def neutralize_delimiters(value: str) -> str:
    """把值里自带的闭合标记打断，避免它在分隔块内提前闭合。"""
    # 只处理闭合标记：输入里出现 <<<END>>> 会让后续所有内容逃出分隔块。
    return value.replace("<<<", "< <<").replace(">>>", ">> >")


def coerce_value(spec: VariableSpec, value: Any) -> Any:
    """按声明类型做最小转换；类型明显不符时按字符串处理并交给渲染报错。"""
    if spec.type == "number":
        if isinstance(value, bool):
            raise TypeError(f"{spec.name} expects number")
        return value
    if spec.type == "boolean":
        return bool(value)
    if spec.type == "list_string":
        if isinstance(value, (list, tuple)):
            return [str(item) for item in value]
        return [str(value)]
    return value if isinstance(value, str) else str(value)


def wrap_value(name: str, value: str) -> str:
    """把一个值包成三行分隔块。"""
    return f"{INPUT_OPEN.format(name=name)}\n{neutralize_delimiters(value)}\n{INPUT_CLOSE}"


def truncate(name: str, value: str, max_len: int | None) -> tuple[str, Truncation | None]:
    """按 max_len 截断。不加省略号：标记会污染原文，截断事实记在 Truncation 里。"""
    if max_len is None or len(value) <= max_len:
        return value, None
    return value[:max_len], Truncation(name=name, original_len=len(value), applied_max_len=max_len)


def prepare_inputs(
    header: TemplateHeader,
    provided: Mapping[str, Any],
    *,
    require_all: bool = True,
) -> WrappedInputs:
    """把调用方给的变量值整体变成「已包裹、已截断」的渲染上下文。

    只有 string 类型的值进分隔块；number / boolean / list_string 保持原生类型，
    这样模板里的 {% if %} 与 {% for %} 仍按类型工作。
    """
    out = WrappedInputs()
    known = {spec.name for spec in header.variables}
    extra = sorted(set(provided) - known)
    if extra:
        raise UnexpectedVariableError(extra, template_id=header.template_id)

    for spec in header.variables:
        if spec.name not in provided or provided[spec.name] is None:
            if spec.required and require_all:
                raise MissingVariableError(spec.name, template_id=header.template_id)
            out.values[spec.name] = "" if spec.type == "string" else None
            continue
        value = coerce_value(spec, provided[spec.name])
        if spec.type == "string":
            text, truncation = truncate(spec.name, str(value), spec.max_len)
            if truncation is not None:
                out.truncations.append(truncation)
            out.values[spec.name] = wrap_value(spec.name, text)
        else:
            out.values[spec.name] = value
    return out
