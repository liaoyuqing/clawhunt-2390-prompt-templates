"""四项加载校验：变量使用对账、版本单调、功能码登记。"""
from __future__ import annotations

from dataclasses import dataclass

from jinja2 import Environment
from jinja2 import nodes
from jinja2.exceptions import TemplateSyntaxError

from .errors import (
    TemplateLoadError,
    UndeclaredVariableError,
    UnknownFeatureError,
    UnusedVariableError,
    VersionOrderError,
)
from .features import is_known_feature, known_features
from .frontmatter import TemplateHeader


# Jinja2 自带的隐式名字，不是模板变量，不该出现在「未声明变量」里。
JINJA_IMPLICIT_NAMES = frozenset({"loop", "self", "super", "varargs", "kwargs", "caller"})


def _target_names(target) -> set[str]:
    """把 {% for a, b in rows %} 这类目标展开成一组被绑定的名字。"""
    if isinstance(target, nodes.Name):
        return {target.name}
    if isinstance(target, nodes.Tuple):
        names: set[str] = set()
        for item in target.items:
            names |= _target_names(item)
        return names
    return set()


def _collect(node, bound: set[str], out: set[str]) -> None:
    """带作用域地遍历语法树：循环目标、宏参数、set 目标都是局部绑定。"""
    if isinstance(node, nodes.For):
        _collect(node.iter, bound, out)
        local = bound | _target_names(node.target)
        for child in list(node.body) + list(node.else_):
            _collect(child, local, out)
        return
    if isinstance(node, nodes.Macro):
        local = bound | set(node.args)
        for default in node.defaults:
            _collect(default, bound, out)
        for child in node.body:
            _collect(child, local, out)
        return
    if isinstance(node, nodes.Assign):
        _collect(node.node, bound, out)
        # 赋值目标本身不算引用（其 ctx 是 store），但它会遮蔽外层同名变量。
        return
    if isinstance(node, nodes.AssignBlock):
        local = bound | _target_names(node.target)
        for child in node.body:
            _collect(child, local, out)
        return
    if isinstance(node, nodes.With):
        local = set(bound)
        for target in node.targets:
            local |= _target_names(target)
        for value in node.values:
            _collect(value, bound, out)
        for child in node.body:
            _collect(child, local, out)
        return
    if isinstance(node, (nodes.CallBlock, nodes.FilterBlock)):
        local = bound | set(getattr(node, "args", ()) or ())
        for child in node.body:
            _collect(child, local, out)
        for child in list(getattr(node, "defaults", ()) or ()):
            _collect(child, local, out)
        return
    if isinstance(node, nodes.Name):
        if node.ctx == "load" and node.name not in bound and node.name not in JINJA_IMPLICIT_NAMES:
            out.add(node.name)
        return
    for child in node.iter_child_nodes():
        _collect(child, bound, out)


def referenced_names(body: str) -> tuple[str, ...]:
    """用 Jinja2 语法树取出正文真正引用到的变量名。

    刻意不用正则扫 {{...}}：正则漏 {% if owner_note %} 这类条件引用，
    也分不清 {% for item in rows %} 里的 item 是循环局部变量而不是模板变量。
    这里按 AST 的作用域遍历，循环目标与宏参数一并视为局部绑定。
    """
    env = Environment(autoescape=False)
    try:
        ast = env.parse(body)
    except TemplateSyntaxError as exc:
        raise TemplateLoadError(f"body is not valid jinja2: {exc.message} (line {exc.lineno})") from exc
    found: set[str] = set()
    _collect(ast, set(), found)
    return tuple(sorted(found))


def check_declared_variables_used(header: TemplateHeader, body: str) -> None:
    """规则 1：头部声明了、正文一次都没引用 → UnusedVariableError。"""
    used = set(referenced_names(body))
    unused = [name for name in header.variable_names if name not in used]
    if unused:
        raise UnusedVariableError(unused, template_id=header.template_id)


def check_no_undeclared_variables(header: TemplateHeader, body: str) -> None:
    """规则 2：正文引用了头部没声明的变量 → UndeclaredVariableError（带变量名）。"""
    declared = set(header.variable_names)
    undeclared = [name for name in referenced_names(body) if name not in declared]
    if undeclared:
        raise UndeclaredVariableError(undeclared, template_id=header.template_id)


def check_feature_code(header: TemplateHeader) -> None:
    """规则 3：feature_code 必须在运营辅助已登记功能白名单里。"""
    if not is_known_feature(header.feature_code):
        raise UnknownFeatureError(
            header.feature_code, known=known_features(), template_id=header.template_id
        )


@dataclass(frozen=True)
class VersionEntry:
    """一条已入库的版本记录：模板 id、版本号、来源文件。"""

    template_id: str
    version: int
    path: str = ""


def check_version_order(template_id: str, versions: list[int]) -> None:
    """规则 4：同一 template_id 的版本号必须严格递增（重复或回退都报错）。"""
    if not versions:
        return
    anomalies: list[str] = []
    for prev, cur in zip(versions, versions[1:]):
        if cur == prev:
            anomalies.append(f"duplicate version v{cur}")
        elif cur < prev:
            anomalies.append(f"version regression v{cur} after v{prev}")
    if anomalies:
        raise VersionOrderError(
            "; ".join(anomalies) + f"; expected strictly increasing from v{versions[0]}",
            template_id=template_id,
        )


def validate_all(header: TemplateHeader, body: str) -> None:
    """按固定顺序跑四项校验，第一个失败即抛出（报错顺序可预期）。"""
    check_feature_code(header)
    check_declared_variables_used(header, body)
    check_no_undeclared_variables(header, body)
