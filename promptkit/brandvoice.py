"""品牌语气自检：极限词检测（与 prompts/partials/brand_voice.md 的用词表同源）。"""
from __future__ import annotations

import re

# 运营文案里禁止出现的极限词。顺序即报告中出现的顺序。
EXTREME_WORDS: tuple[str, ...] = (
    "最",
    "第一",
    "唯一",
    "顶级",
    "绝对",
    "100%",
    "全网",
    "史无前例",
    "国家级",
    "世界级",
    "首家",
    "独家",
)

_PATTERN = re.compile("|".join(re.escape(word) for word in EXTREME_WORDS))


def lint_extreme_words(text: str) -> list[str]:
    """返回文本中命中的极限词（按出现顺序，去重后返回）。"""
    seen: list[str] = []
    for match in _PATTERN.finditer(text):
        word = match.group(0)
        if word not in seen:
            seen.append(word)
    return seen


def assert_brand_voice(text: str) -> None:
    """草稿出厂前的兜底断言：命中极限词即抛错。"""
    hits = lint_extreme_words(text)
    if hits:
        raise ValueError("extreme wording is not allowed: " + ", ".join(hits))
