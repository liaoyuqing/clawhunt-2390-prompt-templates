"""运营辅助已登记功能白名单（feature_code）。"""
from __future__ import annotations

# 本模块只登记「运营辅助」阶段的功能码，新增功能必须先加到这里再写模板。
OPS_FEATURES: dict[str, str] = {
    "ops.weekly_digest": "运营周报摘要：按周汇总会员企业动态与待办",
    "ops.event_summary": "会后总结：把活动记录整理成结构化纪要",
    "ops.campaign_copy": "招商文案：面向会员企业的活动邀约与通稿草稿",
    "ops.visit_brief": "拜访前简报：整理会员企业背景与关注点",
    "ops.review_queue_digest": "复核队列摘要：列出待复核草稿与风险点",
}


def known_features() -> tuple[str, ...]:
    """返回全部已登记功能码（排序后，便于报错文本与文档对齐）。"""
    return tuple(sorted(OPS_FEATURES))


def is_known_feature(code: str) -> bool:
    """判断功能码是否已登记。"""
    return code in OPS_FEATURES


def describe(code: str) -> str:
    """返回功能码的中文说明；未登记时返回空串。"""
    return OPS_FEATURES.get(code, "")
