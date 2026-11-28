"""promptkit 的异常族：每种加载/渲染失败都有稳定的错误码。"""
from __future__ import annotations

from typing import Iterable


class PromptTemplateError(Exception):
    """所有模板错误的基类，带稳定错误码与 template_id 定位。"""

    code = "prompt_template_error"

    def __init__(self, message: str, *, template_id: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.template_id = template_id

    def __str__(self) -> str:
        if self.template_id:
            return f"[{self.code}] {self.template_id}: {self.message}"
        return f"[{self.code}] {self.message}"


class FrontmatterError(PromptTemplateError):
    """YAML 头部不合规：缺字段、未知字段、类型错、命名不合正则。"""

    code = "frontmatter_invalid"


class TemplateLoadError(PromptTemplateError):
    """文件层面无法加载：路径不存在、头部无法解析、文件名与声明版本不一致。"""

    code = "template_load_failed"


class UnusedVariableError(PromptTemplateError):
    """头部声明了变量，正文一次都没引用。"""

    code = "unused_variable"

    def __init__(self, names: Iterable[str], *, template_id: str | None = None) -> None:
        self.names = tuple(sorted(names))
        super().__init__(
            "declared but never used in body: " + ", ".join(self.names),
            template_id=template_id,
        )


class UndeclaredVariableError(PromptTemplateError):
    """正文引用了头部没声明的变量。报错文本必须带变量名（验收标准 1）。"""

    code = "undeclared_variable"

    def __init__(self, names: Iterable[str], *, template_id: str | None = None) -> None:
        self.names = tuple(sorted(names))
        super().__init__(
            "body references variables missing from the front matter: "
            + ", ".join(self.names),
            template_id=template_id,
        )


class VersionOrderError(PromptTemplateError):
    """同一 template_id 的版本号非严格递增（重复、回退、文件名与声明不一致）。"""

    code = "version_order"


class UnknownFeatureError(PromptTemplateError):
    """feature_code 不在运营辅助已登记功能白名单里。"""

    code = "unknown_feature"

    def __init__(self, feature_code: str, *, known: Iterable[str] = (), template_id: str | None = None) -> None:
        self.feature_code = feature_code
        super().__init__(
            f"feature_code {feature_code!r} is not a registered ops feature; "
            "known: " + ", ".join(sorted(known)),
            template_id=template_id,
        )


class UnexpectedVariableError(PromptTemplateError):
    """调用方给了一个模板里根本没声明的变量值（拼错名字最常见）。"""

    code = "unexpected_variable"

    def __init__(self, names: Iterable[str], *, template_id: str | None = None) -> None:
        self.names = tuple(sorted(names))
        super().__init__(
            "values provided for undeclared variables: " + ", ".join(self.names),
            template_id=template_id,
        )


class MissingVariableError(PromptTemplateError):
    """必填变量没有给值（验收标准 2）。消息里带变量名与 template_id。"""

    code = "missing_variable"

    def __init__(self, name: str, *, template_id: str | None = None, cause: str | None = None) -> None:
        self.name = name
        self.cause = cause
        msg = f"required variable {name!r} has no value"
        if cause:
            msg += f" (jinja2: {cause})"
        super().__init__(msg, template_id=template_id)


class VariableTypeError(PromptTemplateError):
    """变量值类型与声明不符（例如把一段自由文本塞进 number）。

    这类错误必须在包裹阶段拦下：number / boolean 是唯一以原生类型进入渲染上下文的值，
    它们的原文不会被分隔块包住，因此不能让任意文本流到那里。
    """

    code = "variable_type"

    def __init__(self, name: str, expected: str, actual: str, *, template_id: str | None = None) -> None:
        self.name = name
        self.expected = expected
        self.actual = actual
        super().__init__(
            f"variable {name!r} declares type {expected} but received {actual}",
            template_id=template_id,
        )


class BlockIntegrityError(PromptTemplateError):
    """渲染结果的分隔块不成对或出现嵌套——说明有内容越出了自己的隔离块。"""

    code = "block_integrity"

    def __init__(self, detail: str, *, template_id: str | None = None) -> None:
        super().__init__(detail, template_id=template_id)


class PartialNotFoundError(PromptTemplateError):
    """头部 partials 里声明的片段在 partials/ 下不存在。"""

    code = "partial_missing"

    def __init__(self, name: str, *, template_id: str | None = None) -> None:
        self.name = name
        super().__init__(f"partial {name!r} not found under partials/", template_id=template_id)
