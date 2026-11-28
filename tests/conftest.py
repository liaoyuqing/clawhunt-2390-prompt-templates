"""共享夹具：仓库内真实模板目录、注册表与示例变量。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from promptkit import TemplateRegistry


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture(scope="session")
def prompts_root(repo_root: Path) -> Path:
    return repo_root / "prompts"


@pytest.fixture(scope="session")
def partials_dir(prompts_root: Path) -> Path:
    return prompts_root / "partials"


@pytest.fixture(scope="session")
def registry(prompts_root: Path) -> TemplateRegistry:
    return TemplateRegistry(prompts_root).load_all()


@pytest.fixture
def weekly_digest_v1(registry: TemplateRegistry):
    return registry.get("weekly_digest", 1)


@pytest.fixture
def weekly_digest_v2(registry: TemplateRegistry):
    return registry.get("weekly_digest", 2)


@pytest.fixture
def sample_values() -> dict:
    """全部虚构：会员企业名一律用代号，数字是编造的样例值。"""
    return {
        "week_label": "第 12 周（虚构样例）",
        "member_count": 7,
        "highlights": [
            "会员企业甲完成一次资源对接，对接方为虚构机构乙",
            "会员企业丙新增两个需求标签",
        ],
        "owner_note": "本周有 2 家会员企业申请场地调换，待确认。",
    }
