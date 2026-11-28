"""模板加载器：扫描目录、建立 template_id → 版本索引、校验版本单调性。"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .errors import TemplateLoadError, VersionOrderError
from .frontmatter import TemplateHeader, parse_header, split_front_matter
from .validate import check_version_order, validate_all

FILE_RE = re.compile(r"^v(?P<version>\d+)\.md$")


@dataclass(frozen=True)
class LoadedTemplate:
    """一条已加载并通过全部校验的模板。"""

    header: TemplateHeader
    body: str
    path: Path

    @property
    def template_id(self) -> str:
        return self.header.template_id

    @property
    def version(self) -> int:
        return self.header.version


def load_template_file(path: str | Path) -> LoadedTemplate:
    """加载单个文件：解析头部 → 文件名与声明一致性 → 四项语义校验。"""
    file_path = Path(path)
    if not file_path.is_file():
        raise TemplateLoadError(f"template file not found: {file_path.name}")
    source = file_path.read_text(encoding="utf-8")
    header = parse_header(source)
    _header_text, body = split_front_matter(source)

    match = FILE_RE.match(file_path.name)
    if match is None:
        raise TemplateLoadError(f"template file must be named v<version>.md, got {file_path.name}")
    path_version = int(match.group("version"))
    if path_version != header.version:
        raise VersionOrderError(
            f"file name says v{path_version} but front matter declares version {header.version}",
            template_id=header.template_id,
        )
    if file_path.parent.name != header.template_id:
        raise TemplateLoadError(
            f"template lives in directory {file_path.parent.name!r} but declares template_id "
            f"{header.template_id!r}",
            template_id=header.template_id,
        )

    validate_all(header, body)
    return LoadedTemplate(header=header, body=body, path=file_path)


class TemplateRegistry:
    """按 prompts_root/ops/<template_id>/v<version>.md 布局扫描的只读注册表。"""

    def __init__(self, prompts_root: str | Path, *, ops_subdir: str = "ops") -> None:
        self.prompts_root = Path(prompts_root)
        self.ops_root = self.prompts_root / ops_subdir
        self.partials_dir = self.prompts_root / "partials"
        self._by_id: dict[str, dict[int, LoadedTemplate]] = {}

    def _sorted_files(self, template_dir: Path) -> list[tuple[int, Path]]:
        files: list[tuple[int, Path]] = []
        for candidate in sorted(template_dir.iterdir()):
            match = FILE_RE.match(candidate.name)
            if match is not None:
                files.append((int(match.group("version")), candidate))
        files.sort(key=lambda item: item[0])
        return files

    def load_all(self) -> "TemplateRegistry":
        """扫描并校验全部模板；任何一条不合规即抛出，不做部分加载。"""
        if not self.ops_root.is_dir():
            raise TemplateLoadError(f"ops template root not found: {self.ops_root.name}")
        registry: dict[str, dict[int, LoadedTemplate]] = {}
        for template_dir in sorted(p for p in self.ops_root.iterdir() if p.is_dir()):
            files = self._sorted_files(template_dir)
            if not files:
                raise TemplateLoadError(
                    f"template directory {template_dir.name!r} has no v<version>.md file",
                    template_id=template_dir.name,
                )

            parsed: list[tuple[int, Path, TemplateHeader, str]] = []
            for path_version, path in files:
                source = path.read_text(encoding="utf-8")
                header = parse_header(source)
                _header_text, body = split_front_matter(source)
                parsed.append((path_version, path, header, body))

            template_id = parsed[0][2].template_id
            for _path_version, path, header, _body in parsed:
                if header.template_id != template_id:
                    raise TemplateLoadError(
                        f"directory {template_dir.name!r} mixes template_id "
                        f"{template_id!r} and {header.template_id!r}",
                        template_id=template_id,
                    )
                if header.template_id != template_dir.name:
                    raise TemplateLoadError(
                        f"template lives in directory {template_dir.name!r} but declares "
                        f"template_id {header.template_id!r}",
                        template_id=header.template_id,
                    )

            # 先按声明版本判单调性，再逐文件比对文件名，报错顺序与错误语义都稳定。
            check_version_order(template_id, [header.version for _v, _p, header, _b in parsed])

            loaded: dict[int, LoadedTemplate] = {}
            for path_version, path, header, body in parsed:
                if path_version != header.version:
                    raise VersionOrderError(
                        f"{path.name} declares version {header.version}",
                        template_id=template_id,
                    )
                validate_all(header, body)
                loaded[header.version] = LoadedTemplate(header=header, body=body, path=path)
            registry[template_id] = loaded
        self._by_id = registry
        return self

    def ids(self) -> tuple[str, ...]:
        return tuple(sorted(self._by_id))

    def versions(self, template_id: str) -> tuple[int, ...]:
        if template_id not in self._by_id:
            raise TemplateLoadError(f"unknown template_id {template_id!r}")
        return tuple(sorted(self._by_id[template_id]))

    def get(self, template_id: str, version: int | None = None) -> LoadedTemplate:
        """取指定版本；version 为 None 时取最高版本（线上默认行为）。"""
        if template_id not in self._by_id:
            raise TemplateLoadError(f"unknown template_id {template_id!r}")
        available = self._by_id[template_id]
        if version is None:
            return available[max(available)]
        if version not in available:
            raise TemplateLoadError(
                f"template {template_id!r} has no v{version}; available: "
                + ", ".join(f"v{v}" for v in sorted(available)),
                template_id=template_id,
            )
        return available[version]
