"""端到端：仓库内全部模板在仓库根目录真实渲染，并对输出做合规自查。"""
from __future__ import annotations

import pytest

from promptkit import lint_extreme_words, render_template

FULL_VALUES = {
    "week_label": "第 12 周（虚构样例）",
    "member_count": 7,
    "highlights": ["会员企业甲完成一次资源对接", "会员企业丙新增两个需求标签"],
    "owner_note": "本周有 2 家会员企业申请场地调换，待确认。",
    "pending_items": ["虚构机构乙的对接时间待确认"],
    "event_name": "会员企业资源对接专场（虚构样例）",
    "event_window": "下月第二周周三下午",
    "audience_note": "定向邀请制造业会员企业",
}


def test_every_template_renders_into_two_messages(registry, partials_dir):
    rendered = 0
    for template_id in registry.ids():
        for version in registry.versions(template_id):
            template = registry.get(template_id, version)
            values = {
                name: FULL_VALUES[name]
                for name in template.header.variable_names
                if name in FULL_VALUES
            }
            result = render_template(template.header, template.body, values, partials_dir)
            assert [m.role for m in result.messages] == ["system", "user"]
            assert result.system.strip()
            assert result.user.strip()
            rendered += 1
    assert rendered == 3  # weekly_digest v1 / v2 + campaign_copy v1


def test_rendered_user_messages_pass_brand_voice_lint(registry, partials_dir):
    """渲染出来的用户侧正文不得含极限词（模板里已经写死这条要求）。"""
    for template_id in registry.ids():
        template = registry.get(template_id)
        values = {
            name: FULL_VALUES[name]
            for name in template.header.variable_names
            if name in FULL_VALUES
        }
        result = render_template(template.header, template.body, values, partials_dir)
        assert lint_extreme_words(result.user) == [], f"{template_id}: 命中极限词"


def test_system_message_mentions_draft_review_queue(registry, partials_dir):
    """safety_rules 的核心要求必须真的出现在 system 里（草稿进复核队列）。"""
    template = registry.get("weekly_digest", 1)
    values = {name: FULL_VALUES[name] for name in template.header.variable_names if name in FULL_VALUES}
    result = render_template(template.header, template.body, values, partials_dir)
    for phrase in ("待确认", "复核队列", "不编造", "不计算金额"):
        assert phrase in result.system, phrase


def test_two_versions_of_same_template_differ_in_system_block(registry, partials_dir):
    v1 = registry.get("weekly_digest", 1)
    v2 = registry.get("weekly_digest", 2)
    values = {
        "week_label": "第 12 周",
        "member_count": 7,
        "highlights": ["会员企业甲完成一次资源对接"],
    }
    r1 = render_template(v1.header, v1.body, values, partials_dir)
    r2 = render_template(v2.header, v2.body, values, partials_dir)
    assert "五段" in r2.user and "四段" in r1.user
