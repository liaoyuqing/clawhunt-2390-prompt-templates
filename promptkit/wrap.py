"""用户输入的隔离包裹：<<<INPUT 名称>>> ... <<<END>>> 分隔块与 max_len 截断。

两条设计约束（都由用例钉住）：

1. 分隔块必须自洽可验 —— 转义后不得再出现三个连续的左尖括号或右尖括号，
   否则「值里自带闭合标记」这种输入就能把后面的模板文本顶成指令。
2. number / boolean 这类以原生类型进入渲染上下文的值，必须先在包裹阶段做严格类型校验，
   不能让自由文本绕过分隔块直接流到模板里。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from .errors import MissingVariableError, UnexpectedVariableError, VariableTypeError
from .frontmatter import TemplateHeader, VariableSpec

INPUT_OPEN = "<<<INPUT {name}>>>"
INPUT_CLOSE = "<<<END>>>"

# 转义后逐处替换：把 ASCII 尖括号换成全角符号，保证结果里不再出现任何三连尖括号。
NEUTRAL_OPEN = "‹‹‹"
NEUTRAL_CLOSE = "›››"


@dataclass(frozen=True)
class Truncation:
    """一次被 max_len 截断的记录（长度都是字符数，不是字节数）。"""

    name: str
    original_len: int
    applied_max_len: int


@dataclass(frozen=True)
class Neutralization:
    """一次分隔标记转义的记录：原始出现次数（替换后该次数必然归零）。"""

    name: str
    open_markers: int
    close_markers: int

    @property
    def changed(self) -> bool:
        return (self.open_markers + self.close_markers) > 0


@dataclass
class WrappedInputs:
    """包裹后的变量值 + 值类型信息 + 截断与转义记录。"""

    values: dict[str, Any] = field(default_factory=dict)
    truncations: list[Truncation] = field(default_factory=list)
    neutralizations: list[Neutralization] = field(default_factory=list)


def count_markers(value: str) -> tuple[int, int]:
    """统计值里自带的开启与闭合标记出现次数，用于生成可核验的转义记录。"""
    return value.count("<<<"), value.count(">>>")


def neutralize_delimiters(value: str) -> str:
    """把值里自带的开启/闭合标记换成不会与分隔块混淆的全角符号。

    不用「插空格」那种做法：插入空格会改变原文语义，而且替换后仍可能拼出新的三字符组合。
    这里逐处整体替换，替换结果里不存在 ASCII 的尖括号，因此不可能再闭合或伪造分隔块。
    """
    return value.replace("<<<", NEUTRAL_OPEN).replace(">>>", NEUTRAL_CLOSE)


def coerce_value(spec: VariableSpec, value: Any) -> Any:
    """按声明类型做严格转换；类型不符直接抛错，不做「当字符串处理」的兜底。

    number / boolean / list_string 的值会以原生类型进入渲染上下文、不经分隔块，
    所以这里是唯一的把关点：自由文本绝不能从这里溜进去。
    """
    if spec.type == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise VariableTypeError(spec.name, "number", type(value).__name__)
        return value
    if spec.type == "boolean":
        if not isinstance(value, bool):
            raise VariableTypeError(spec.name, "boolean", type(value).__name__)
        return value
    if spec.type == "list_string":
        if not isinstance(value, (list, tuple)):
            raise VariableTypeError(spec.name, "list_string", type(value).__name__)
        for item in value:
            if not isinstance(item, str):
                raise VariableTypeError(spec.name, "list_string", type(item).__name__)
        return [neutralize_delimiters(item) for item in value]
    if not isinstance(value, str):
        raise VariableTypeError(spec.name, "string", type(value).__name__)
    return value


def wrap_value(name: str, value: str) -> str:
    """把一个值包成三行分隔块。"""
    return f"{INPUT_OPEN.format(name=name)}\n{neutralize_delimiters(value)}\n{INPUT_CLOSE}"


def truncate(name: str, value: str, max_len: int | None) -> tuple[str, Truncation | None]:
    """按 max_len 截断。不加省略号：标记会污染原文，截断事实记在 Truncation 里。"""
    if max_len is None or len(value) <= max_len:
        return value, None
    return value[:max_len], Truncation(name=name, original_len=len(value), applied_max_len=max_len)


def check_block_integrity(text: str, *, template_id: str | None = None) -> int:
    """渲染结果的自查：分隔块必须成对、按序、不嵌套；返回成对块数。

    这是最后一道防线：无论模板正文怎么写，只要渲染结果的块结构不自洽，
    就说明有内容越出了自己的隔离块，直接报错而不是把结果发出去。
    """
    from .errors import BlockIntegrityError

    depth = 0
    pairs = 0
    cursor = 0
    while cursor < len(text):
        open_at = text.find("<<<INPUT ", cursor)
        close_at = text.find(INPUT_CLOSE, cursor)
        if open_at == -1 and close_at == -1:
            break
        if open_at != -1 and (close_at == -1 or open_at < close_at):
            if depth != 0:
                raise BlockIntegrityError(
                    "nested delimiter block: an input block opened before the previous one closed",
                    template_id=template_id,
                )
            depth = 1
            cursor = open_at + len("<<<INPUT ")
        else:
            if depth == 0:
                raise BlockIntegrityError(
                    "orphan close marker: <<<END>>> appears before any <<<INPUT name>>>",
                    template_id=template_id,
                )
            depth = 0
            pairs += 1
            cursor = close_at + len(INPUT_CLOSE)
    if depth != 0:
        raise BlockIntegrityError(
            "unclosed delimiter block: an input block was never closed",
            template_id=template_id,
        )
    return pairs


def prepare_inputs(
    header: TemplateHeader,
    provided: Mapping[str, Any],
    *,
    require_all: bool = True,
) -> WrappedInputs:
    """把调用方给的变量值整体变成「已校验、已截断、已包裹」的渲染上下文。"""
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
        raw = provided[spec.name]
        value = coerce_value(spec, raw)
        # 标记计数取自「转义前」的原始值：转义之后必然归零，计数才有核验意义。
        if isinstance(raw, str):
            opens, closes = count_markers(raw)
        elif isinstance(raw, (list, tuple)):
            pairs = [count_markers(item) for item in raw if isinstance(item, str)]
            opens = sum(pair[0] for pair in pairs)
            closes = sum(pair[1] for pair in pairs)
        else:
            opens, closes = 0, 0
        if opens or closes:
            out.neutralizations.append(
                Neutralization(name=spec.name, open_markers=opens, close_markers=closes)
            )
        if spec.type == "string":
            text, truncation = truncate(spec.name, value, spec.max_len)
            if truncation is not None:
                out.truncations.append(truncation)
            out.values[spec.name] = wrap_value(spec.name, text)
        else:
            out.values[spec.name] = value
    return out
