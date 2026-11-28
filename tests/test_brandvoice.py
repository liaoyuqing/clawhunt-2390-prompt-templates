"""品牌语气自检：极限词检测与正反向对照。"""
from __future__ import annotations

import pytest

from promptkit import assert_brand_voice, lint_extreme_words
from promptkit.brandvoice import EXTREME_WORDS


def test_clean_ops_copy_has_no_extreme_words():
    text = "本周共有 7 家会员企业到场，2 家提出资源对接需求，下一步由对接人补齐待确认项。"
    assert lint_extreme_words(text) == []


def test_extreme_words_are_reported_in_order_without_duplicates():
    text = "我们是行业唯一的顶级资源对接平台，也是全网唯一的会员制组织。"
    assert lint_extreme_words(text) == ["唯一", "顶级", "全网"]


def test_assert_brand_voice_raises_and_names_the_word():
    with pytest.raises(ValueError) as exc:
        assert_brand_voice("这是第一场会员企业专场。")
    assert "第一" in str(exc.value)


def test_word_list_covers_the_documented_set():
    for word in ("最", "第一", "唯一", "顶级", "绝对", "100%"):
        assert word in EXTREME_WORDS
