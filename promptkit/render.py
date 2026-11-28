"""沙箱渲染：SandboxedEnvironment + StrictUndefined，输出 [system, user] 两条消息。"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

from jinja2 import FileSystemLoader, StrictUndefined, TemplateSyntaxError
from jinja2.exceptions import SecurityError, UndefinedError
from jinja2.sandbox import SandboxedEnvironment

from .errors import MissingVariableError, TemplateLoadError
from .frontmatter import TemplateHeader
from .wrap import Neutralization, check_block_integrity, prepare_inputs

SYSTEM_BLOCK_RE = re.compile(
    r"\{%\s*block\s+system\s*%\}(?P<body>.*?)\{%\s*endblock\s*%\}",
    re.DOTALL,
)
UNDEFINED_NAME_RE = re.compile(r"'([^']+)' is undefined")


def build_environment(partials_dir: str | Path) -> SandboxedEnvironment:
    """构造沙箱环境：禁止属性穿透到危险对象，未定义变量一律抛错。"""
    env = SandboxedEnvironment(
        loader=FileSystemLoader(str(partials_dir)),
        undefined=StrictUndefined,
        autoescape=False,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=False,
    )
    return env


@dataclass(frozen=True)
class ChatMessage:
    """一条待发送的消息；role 只有 system / user 两种。"""

    role: str
    content: str


@dataclass
class RenderResult:
    """渲染结果：两条消息 + 本次发生的截断记录。"""

    template_id: str
    version: int
    messages: list[ChatMessage] = field(default_factory=list)
    truncations: list[Truncation] = field(default_factory=list)
    neutralizations: list[Neutralization] = field(default_factory=list)

    @property
    def system(self) -> str:
        return self.messages[0].content

    @property
    def user(self) -> str:
        return self.messages[1].content


def extract_system_block(body: str) -> tuple[str | None, str]:
    """把正文里的 {% block system %} 取出来，返回 (system 片段, 去掉该块的正文)。"""
    match = SYSTEM_BLOCK_RE.search(body)
    if match is None:
        return None, body
    system_source = match.group("body").strip("\n")
    user_source = (body[: match.start()] + body[match.end():]).strip("\n")
    return system_source, user_source


def load_partial_texts(
    partials_dir: str | Path, names: tuple[str, ...]
) -> list[tuple[str, str]]:
    """按声明顺序读片段全文（不渲染），返回 [(名字, 文本)]。"""
    base = Path(partials_dir)
    out: list[tuple[str, str]] = []
    for name in names:
        path = base / f"{name}.md"
        if not path.is_file():
            from .errors import PartialNotFoundError

            raise PartialNotFoundError(name)
        out.append((name, path.read_text(encoding="utf-8").strip("\n")))
    return out


def _render_source(env: SandboxedEnvironment, source: str, context: Mapping[str, Any], header: TemplateHeader) -> str:
    """渲染一段源码，把 Jinja2 的未定义错误翻译成本模块的 MissingVariableError。"""
    try:
        template = env.from_string(source)
        return template.render(**context)
    except UndefinedError as exc:
        message = str(exc)
        match = UNDEFINED_NAME_RE.search(message)
        name = match.group(1) if match else "<unknown>"
        raise MissingVariableError(name, template_id=header.template_id, cause=message) from exc
    except SecurityError as exc:  # 沙箱拦下的越权访问
        raise TemplateLoadError(f"sandbox blocked template behaviour: {exc}") from exc
    except TemplateSyntaxError as exc:
        raise TemplateLoadError(f"body is not valid jinja2: {exc.message} (line {exc.lineno})") from exc


def render_template(
    header: TemplateHeader,
    body: str,
    provided: Mapping[str, Any],
    partials_dir: str | Path,
) -> RenderResult:
    """渲染一条模板，输出固定顺序的 [system, user]。

    system = 声明的片段全文（按声明顺序拼接）+ 模板里 {% block system %} 的内容；
    user = 去掉 system 块后的主体正文。所有字符串变量值都已包在分隔块里。
    """
    env = build_environment(partials_dir)
    prepared = prepare_inputs(header, provided)
    system_source, user_source = extract_system_block(body)

    system_parts: list[str] = [text for _name, text in load_partial_texts(partials_dir, header.partials)]
    if system_source:
        rendered_system = _render_source(env, system_source, prepared.values, header).strip("\n")
        if rendered_system:
            system_parts.append(rendered_system)
    system_text = "\n\n".join(part for part in system_parts if part)

    user_text = _render_source(env, user_source, prepared.values, header).strip("\n")
    # 最后一道防线：块结构不自洽就不返回结果，避免内容越出隔离块。
    check_block_integrity(user_text, template_id=header.template_id)
    check_block_integrity(system_text, template_id=header.template_id)
    return RenderResult(
        template_id=header.template_id,
        version=header.version,
        messages=[ChatMessage(role="system", content=system_text), ChatMessage(role="user", content=user_text)],
        truncations=list(prepared.truncations),
        neutralizations=list(prepared.neutralizations),
    )
