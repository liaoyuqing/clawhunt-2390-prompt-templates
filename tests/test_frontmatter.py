"""YAML 头部解析的严格性：白名单、必填、类型、命名。"""
from __future__ import annotations

import pytest

from promptkit import FrontmatterError, parse_header, split_front_matter


def _doc(header_yaml: str, body: str = "正文 {{ week_label }}") -> str:
    return f"---\n{header_yaml}\n---\n{body}\n"


MINIMAL = "\n".join([
    "template_id: probe",
    "version: 1",
    "feature_code: ops.weekly_digest",
    "variables:",
    "  - name: week_label",
    "    type: string",
    "    max_len: 40",
])


def test_split_front_matter_returns_header_and_body():
    header, body = split_front_matter(_doc(MINIMAL))
    assert "template_id: probe" in header
    assert body.strip() == "正文 {{ week_label }}"


def test_missing_leading_delimiter_is_rejected():
    with pytest.raises(FrontmatterError) as exc:
        split_front_matter("template_id: probe\nversion: 1\n")
    assert "--- delimited" in str(exc.value)


def test_unclosed_front_matter_is_rejected():
    with pytest.raises(FrontmatterError) as exc:
        split_front_matter("---\ntemplate_id: probe\n正文")
    assert "never closed" in str(exc.value)


def test_happy_path_parses_every_declared_field():
    header = parse_header(_doc(MINIMAL))
    assert header.template_id == "probe"
    assert header.version == 1
    assert header.feature_code == "ops.weekly_digest"
    assert header.variable_names == ("week_label",)
    assert header.variables[0].max_len == 40


def test_unknown_header_key_is_rejected_not_ignored():
    bad = MINIMAL + "\nowner_team: ops"
    with pytest.raises(FrontmatterError) as exc:
        parse_header(_doc(bad))
    assert "unknown key" in str(exc.value)
    assert "owner_team" in str(exc.value)


def test_missing_required_header_key_is_rejected():
    bad = MINIMAL.replace("feature_code: ops.weekly_digest\n", "")
    with pytest.raises(FrontmatterError) as exc:
        parse_header(_doc(bad))
    assert "feature_code" in str(exc.value)


def test_version_must_be_positive_integer():
    for value in ("0", "-2", "\"1\""):
        bad = MINIMAL.replace("version: 1", f"version: {value}")
        with pytest.raises(FrontmatterError):
            parse_header(_doc(bad))


def test_variable_name_must_match_pattern():
    bad = MINIMAL.replace("name: week_label", "name: Week-Label")
    with pytest.raises(FrontmatterError) as exc:
        parse_header(_doc(bad))
    assert "must match" in str(exc.value)


def test_max_len_only_valid_for_string_type():
    bad = MINIMAL.replace("type: string", "type: number")
    with pytest.raises(FrontmatterError) as exc:
        parse_header(_doc(bad))
    assert "only meaningful for type string" in str(exc.value)


def test_duplicate_variable_names_are_rejected():
    bad = MINIMAL + "\n  - name: week_label\n    type: string"
    with pytest.raises(FrontmatterError) as exc:
        parse_header(_doc(bad))
    assert "duplicate variable name" in str(exc.value)
