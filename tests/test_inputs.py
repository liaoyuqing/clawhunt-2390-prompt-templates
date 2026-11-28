"""补充用例：给未声明变量传值、以及跨模板的端到端一致性。"""
from __future__ import annotations

import pytest

from promptkit import (
    PartialNotFoundError,
    UnexpectedVariableError,
    prepare_inputs,
    render_template,
)


def test_value_for_undeclared_variable_is_rejected(weekly_digest_v1):
    """给一个模板里没声明的变量传值（多为拼错名字）→ UnexpectedVariableError。"""
    with pytest.raises(UnexpectedVariableError) as exc:
        prepare_inputs(
            weekly_digest_v1.header,
            {"week_label": "第 12 周", "member_count": 3, "highlights": ["a"], "week_lable": "拼错的名字"},
        )
    assert "week_lable" in str(exc.value)


def test_optional_string_without_value_becomes_empty_block(weekly_digest_v1, partials_dir):
    """可选变量不给值时给空串，仍进入分隔块（模板里 {% if %} 判空）。"""
    result = render_template(
        weekly_digest_v1.header,
        weekly_digest_v1.body,
        {"week_label": "第 12 周", "member_count": 3, "highlights": ["会员企业甲完成一次资源对接"]},
        partials_dir,
    )
    assert "运营备注" not in result.user
    assert result.truncations == []


def test_every_string_variable_is_wrapped_in_its_own_block(weekly_digest_v2, partials_dir):
    """三个 string 变量各自被包一层分隔块，number 与 list_string 不进块。"""
    result = render_template(
        weekly_digest_v2.header,
        weekly_digest_v2.body,
        {
            "week_label": "第 12 周",
            "member_count": 7,
            "highlights": ["会员企业甲完成一次资源对接"],
            "owner_note": "待确认项见下",
            "pending_items": ["虚构机构乙的对接时间待确认"],
        },
        partials_dir,
    )
    assert result.user.count("<<<INPUT ") == 2
    assert result.user.count("<<<END>>>") == 2
    assert "<<<INPUT member_count>>>" not in result.user
    assert "<<<INPUT highlights>>>" not in result.user


def test_partial_not_found_names_the_missing_file(tmp_path, registry):
    """partials 目录里缺文件 → PartialNotFoundError 指出缺哪个片段。"""
    template = registry.get("campaign_copy", 1)
    values = {
        "event_name": "会员企业资源对接专场（虚构样例）",
        "event_window": "下月第二周周三下午",
    }
    with pytest.raises(PartialNotFoundError) as exc:
        render_template(template.header, template.body, values, tmp_path)
    assert exc.value.name == "brand_voice"
    assert "not found under partials/" in str(exc.value)
