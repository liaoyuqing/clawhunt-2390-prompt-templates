"""把示例模板渲染成一份可读样例，落到 docs/render-sample.md（交付证据之一）。"""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from promptkit import TemplateRegistry, render_template

PROMPTS = REPO_ROOT / "prompts"
PARTIALS = PROMPTS / "partials"

# 全部虚构：机构名用代号，数字为样例值。
VALUES = {
    "week_label": "第 12 周（虚构样例）",
    "member_count": 7,
    "highlights": [
        "会员企业甲完成一次资源对接，对接方为虚构机构乙",
        "会员企业丙新增两个需求标签",
    ],
    "owner_note": "本周有 2 家会员企业申请场地调换，待确认。",
    "pending_items": ["虚构机构乙的对接时间待确认"],
    "event_name": "会员企业资源对接专场（虚构样例）",
    "event_window": "下月第二周周三下午",
}


def main() -> int:
    registry = TemplateRegistry(PROMPTS).load_all()
    chunks: list[str] = [
        "# 渲染样例（由 scripts/render_demo.py 生成）",
        "",
        "下面每一节都是一次真实渲染：输入全部是虚构样例值，输出为 [system, user] 两条消息。",
        "",
    ]
    for template_id in registry.ids():
        for version in registry.versions(template_id):
            template = registry.get(template_id, version)
            declared = set(template.header.variable_names)
            values = {name: VALUES[name] for name in declared if name in VALUES}
            result = render_template(template.header, template.body, values, PARTIALS)
            chunks.append(f"## {template_id} v{version}")
            chunks.append("")
            chunks.append(
                f"- 消息条数：{len(result.messages)}（" + " / ".join(m.role for m in result.messages) + "）"
            )
            chunks.append(f"- system 长度：{len(result.system)} 字符")
            chunks.append(f"- user 长度：{len(result.user)} 字符")
            chunks.append(f"- 截断记录：{len(result.truncations)} 条")
            chunks.append("")
            for message in result.messages:
                chunks.append(f"### {message.role}")
                chunks.append("")
                chunks.append("```text")
                chunks.append(message.content)
                chunks.append("```")
                chunks.append("")
    out = REPO_ROOT / "docs" / "render-sample.md"
    out.write_text("\n".join(chunks) + "\n", encoding="utf-8")
    print(f"wrote {out.relative_to(REPO_ROOT)} lines={len(chunks)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
