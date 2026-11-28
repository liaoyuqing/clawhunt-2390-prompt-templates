"""四项加载校验：未声明变量（AC1）、未使用变量、版本单调、功能码登记。"""
from __future__ import annotations

import pytest

from promptkit import (
    TemplateRegistry,
    UndeclaredVariableError,
    UnknownFeatureError,
    UnusedVariableError,
    VersionOrderError,
    check_version_order,
    load_template_file,
    referenced_names,
)


def test_ac1_undeclared_variable_in_body_is_rejected_with_name(repo_root):
    """AC1：正文用了未声明的变量，加载报错并指出变量名。"""
    with pytest.raises(UndeclaredVariableError) as exc:
        load_template_file(repo_root / "examples" / "undeclared_var" / "v1.md")
    assert "missing_owner" in str(exc.value)
    assert exc.value.names == ("missing_owner",)
    assert exc.value.code == "undeclared_variable"


def test_ac1_undeclared_variable_detected_inside_conditional():
    """正则只扫 {{ }} 会漏掉 {% if %} 条件里的引用，这里断言 AST 能抓到。"""
    body = "{% if unlisted_flag %}有补充说明{% endif %}\n正文 {{ declared_one }}"
    assert referenced_names(body) == ("declared_one", "unlisted_flag")


def test_declared_but_unused_variable_is_rejected(repo_root):
    with pytest.raises(UnusedVariableError) as exc:
        load_template_file(repo_root / "examples" / "unused_var" / "v1.md")
    assert "sponsor_name" in str(exc.value)


def test_loop_targets_and_implicit_names_are_not_treated_as_variables():
    body = "{% for row in rows %}{{ loop.index }}:{{ row }}{% endfor %}{{ title }}"
    assert referenced_names(body) == ("rows", "title")


def test_unknown_feature_code_is_rejected(repo_root):
    with pytest.raises(UnknownFeatureError) as exc:
        load_template_file(repo_root / "examples" / "unknown_feature" / "v1.md")
    assert "ops.payroll_export" in str(exc.value)
    assert "ops.weekly_digest" in str(exc.value)


def test_version_regression_and_duplicate_are_rejected():
    with pytest.raises(VersionOrderError) as exc:
        check_version_order("weekly_digest", [1, 2, 2])
    assert "duplicate version v2" in str(exc.value)

    with pytest.raises(VersionOrderError) as exc:
        check_version_order("weekly_digest", [1, 3, 2])
    assert "version regression v2 after v3" in str(exc.value)


def test_version_regress_example_directory_is_rejected(repo_root):
    """版本回退样例：v2.md 里声明 version: 1 → 文件名与声明不一致即报错。"""
    with pytest.raises(VersionOrderError) as exc:
        load_template_file(repo_root / "examples" / "version_regress" / "v2.md")
    assert "file name says v2" in str(exc.value)


def test_registry_rejects_duplicate_versions(tmp_path):
    """注册表层面也拦重复版本：两个文件都声明 version: 1。"""
    ops = tmp_path / "ops" / "dup_version"
    ops.mkdir(parents=True)
    (tmp_path / "partials").mkdir()
    (tmp_path / "partials" / "safety_rules.md").write_text("规则", encoding="utf-8")
    doc = "\n".join([
        "---",
        "template_id: dup_version",
        "version: 1",
        "feature_code: ops.event_summary",
        "variables:",
        "  - name: event_name",
        "    type: string",
        "    max_len: 20",
        "partials:",
        "  - safety_rules",
        "---",
        "总结 {{ event_name }}",
        "",
    ])
    (ops / "v1.md").write_text(doc, encoding="utf-8")
    (ops / "v3.md").write_text(doc, encoding="utf-8")
    with pytest.raises(VersionOrderError) as exc:
        TemplateRegistry(tmp_path).load_all()
    assert "duplicate version v1" in str(exc.value)
