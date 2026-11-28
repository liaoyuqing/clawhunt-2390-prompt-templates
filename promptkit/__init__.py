"""promptkit：运营辅助提示词模板的加载、校验与沙箱渲染。"""
from __future__ import annotations

from .brandvoice import EXTREME_WORDS, assert_brand_voice, lint_extreme_words
from .errors import (
    BlockIntegrityError,
    FrontmatterError,
    MissingVariableError,
    PartialNotFoundError,
    PromptTemplateError,
    TemplateLoadError,
    UndeclaredVariableError,
    UnexpectedVariableError,
    UnknownFeatureError,
    VariableTypeError,
    UnusedVariableError,
    VersionOrderError,
)
from .features import OPS_FEATURES, describe, is_known_feature, known_features
from .frontmatter import TemplateHeader, VariableSpec, parse_header, split_front_matter
from .loader import LoadedTemplate, TemplateRegistry, load_template_file
from .render import ChatMessage, RenderResult, build_environment, render_template
from .validate import (
    check_declared_variables_used,
    check_feature_code,
    check_no_undeclared_variables,
    check_version_order,
    referenced_names,
    validate_all,
)
from .wrap import (
    check_block_integrity,
    count_markers,
    Neutralization,
    Truncation,
    WrappedInputs,
    neutralize_delimiters,
    prepare_inputs,
    truncate,
    wrap_value,
)

__all__ = [
    "BlockIntegrityError",
    "check_block_integrity",
    "count_markers",
    "EXTREME_WORDS",
    "assert_brand_voice",
    "lint_extreme_words",
    "FrontmatterError",
    "MissingVariableError",
    "PartialNotFoundError",
    "PromptTemplateError",
    "TemplateLoadError",
    "UndeclaredVariableError",
    "UnexpectedVariableError",
    "VariableTypeError",
    "UnknownFeatureError",
    "UnusedVariableError",
    "VersionOrderError",
    "OPS_FEATURES",
    "describe",
    "is_known_feature",
    "known_features",
    "TemplateHeader",
    "VariableSpec",
    "parse_header",
    "split_front_matter",
    "LoadedTemplate",
    "TemplateRegistry",
    "load_template_file",
    "ChatMessage",
    "RenderResult",
    "build_environment",
    "render_template",
    "check_declared_variables_used",
    "check_feature_code",
    "check_no_undeclared_variables",
    "check_version_order",
    "referenced_names",
    "validate_all",
    "Neutralization",
    "Truncation",
    "WrappedInputs",
    "neutralize_delimiters",
    "prepare_inputs",
    "truncate",
    "wrap_value",
]
