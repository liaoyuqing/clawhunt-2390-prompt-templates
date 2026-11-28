"""注册表与文件布局校验。"""
from __future__ import annotations

import pytest

from promptkit import TemplateLoadError, TemplateRegistry


def test_registry_indexes_both_templates_with_their_versions(registry):
    assert registry.ids() == ("campaign_copy", "weekly_digest")
    assert registry.versions("weekly_digest") == (1, 2)
    assert registry.versions("campaign_copy") == (1,)


def test_get_without_version_returns_highest(registry):
    assert registry.get("weekly_digest").version == 2
    assert registry.get("weekly_digest", 1).version == 1


def test_get_missing_version_lists_available(registry):
    with pytest.raises(TemplateLoadError) as exc:
        registry.get("weekly_digest", 9)
    assert "no v9" in str(exc.value)
    assert "v1, v2" in str(exc.value)


def test_unknown_template_id_is_rejected(registry):
    with pytest.raises(TemplateLoadError) as exc:
        registry.get("not_a_template")
    assert "unknown template_id" in str(exc.value)


def test_template_directory_name_must_match_declared_template_id(tmp_path):
    ops = tmp_path / "ops" / "directory_name"
    ops.mkdir(parents=True)
    (tmp_path / "partials").mkdir()
    (ops / "v1.md").write_text(
        "\n".join([
            "---",
            "template_id: declared_name",
            "version: 1",
            "feature_code: ops.event_summary",
            "variables:",
            "  - name: event_name",
            "    type: string",
            "    max_len: 20",
            "---",
            "总结 {{ event_name }}",
            "",
        ]),
        encoding="utf-8",
    )
    with pytest.raises(TemplateLoadError) as exc:
        TemplateRegistry(tmp_path).load_all()
    assert "declares template_id" in str(exc.value)


def test_missing_partial_is_reported_at_render_time(registry, tmp_path, sample_values):
    from promptkit import PartialNotFoundError, render_template

    template = registry.get("weekly_digest", 1)
    with pytest.raises(PartialNotFoundError) as exc:
        render_template(template.header, template.body, sample_values, tmp_path)
    assert "brand_voice" in str(exc.value)
