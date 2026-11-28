"""沙箱渲染：StrictUndefined 包装（AC2）与 system 消息拼接（AC4）。"""
from __future__ import annotations

import pytest

from promptkit import MissingVariableError, build_environment, render_template


def _values(**overrides):
    base = {
        "week_label": "第 12 周（虚构样例）",
        "member_count": 7,
        "highlights": ["会员企业甲完成一次资源对接", "会员企业丙新增两个需求标签"],
        "owner_note": "本周有 2 家会员企业申请场地调换，待确认。",
    }
    base.update(overrides)
    return base


def test_ac2_missing_required_variable_raises_named_exception(weekly_digest_v1, partials_dir):
    """AC2：缺必填变量 → MissingVariableError，消息里带变量名与 template_id。"""
    values = _values()
    del values["week_label"]
    with pytest.raises(MissingVariableError) as exc:
        render_template(weekly_digest_v1.header, weekly_digest_v1.body, values, partials_dir)
    assert "week_label" in str(exc.value)
    assert exc.value.name == "week_label"
    assert exc.value.code == "missing_variable"
    assert exc.value.template_id == "weekly_digest"


def test_ac2_reverse_control_renders_when_every_variable_is_supplied(weekly_digest_v1, partials_dir):
    """反向对照：给齐变量则渲染成功，不再抛异常。"""
    result = render_template(weekly_digest_v1.header, weekly_digest_v1.body, _values(), partials_dir)
    assert [m.role for m in result.messages] == ["system", "user"]
    assert "第 12 周（虚构样例）" in result.user
    assert "7 家" in result.user


def test_ac4_system_message_contains_full_safety_rules(weekly_digest_v1, partials_dir):
    """AC4：system 消息逐字包含 safety_rules.md 全文。"""
    safety_text = (partials_dir / "safety_rules.md").read_text(encoding="utf-8").strip("\n")
    result = render_template(weekly_digest_v1.header, weekly_digest_v1.body, _values(), partials_dir)
    assert safety_text in result.system
    assert len(result.system) >= len(safety_text)
    assert result.system.startswith("草稿"[:0] + result.system.split("\n")[0])


def test_ac4_reverse_control_without_partial_does_not_contain_it(prompts_root, partials_dir, registry):
    """反向对照：把 partials 里的 safety_rules 去掉 → system 里就没有这段。"""
    template = registry.get("weekly_digest", 1)
    safety_text = (partials_dir / "safety_rules.md").read_text(encoding="utf-8").strip("\n")
    assert safety_text in render_template(template.header, template.body, _values(), partials_dir).system

    stripped = template.header.__class__(**{
        **template.header.__dict__,
        "partials": tuple(p for p in template.header.partials if p != "safety_rules"),
    })
    without = render_template(stripped, template.body, _values(), partials_dir)
    assert safety_text not in without.system
    brand_text = (partials_dir / "brand_voice.md").read_text(encoding="utf-8").strip("\n")
    assert brand_text in without.system  # 只去掉 safety_rules，brand_voice 仍在


def test_system_block_from_template_is_appended_after_partials(weekly_digest_v1, partials_dir):
    result = render_template(weekly_digest_v1.header, weekly_digest_v1.body, _values(), partials_dir)
    brand_text = (partials_dir / "brand_voice.md").read_text(encoding="utf-8").strip("\n")
    safety_text = (partials_dir / "safety_rules.md").read_text(encoding="utf-8").strip("\n")
    assert result.system.index(brand_text) < result.system.index(safety_text)
    assert "分隔块给出的内容" in result.system.split(safety_text)[-1]
    assert "{% block system %}" not in result.system


def test_undefined_name_from_nested_expression_is_also_wrapped(weekly_digest_v1, partials_dir):
    """StrictUndefined 在属性链上触发时也要被翻成 MissingVariableError，且名字带出来。"""
    broken_body = weekly_digest_v1.body + "\n补充：{{ reviewer_note.upper() }}"
    with pytest.raises(MissingVariableError) as exc:
        render_template(weekly_digest_v1.header, broken_body, _values(), partials_dir)
    assert exc.value.name == "reviewer_note"
    assert exc.value.template_id == "weekly_digest"


def test_sandbox_blocks_attribute_access_to_dunders(weekly_digest_v1, partials_dir):
    """沙箱环境：{% raw %}{{ x.__class__ }}{% endraw %} 这类越权访问被拦。"""
    body = "正文\n\n{{ week_label.__class__.__mro__ }}"
    with pytest.raises(Exception) as exc:
        render_template(weekly_digest_v1.header, body, _values(), partials_dir)
    assert "sandbox" in str(exc.value).lower() or "undefined" in str(exc.value).lower()


def test_environment_uses_strict_undefined(partials_dir):
    env = build_environment(partials_dir)
    with pytest.raises(Exception):
        env.from_string("{{ nope }}").render()
