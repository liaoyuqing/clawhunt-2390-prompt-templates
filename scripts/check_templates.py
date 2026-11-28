"""本地校验命令：加载全部模板并把索引打到 stdout（CI 与本地都用它）。"""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from promptkit import PromptTemplateError, TemplateRegistry, known_features


def main(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    prompts_root = Path(args[0]) if args else REPO_ROOT / "prompts"
    print(f"prompts_root={prompts_root}")
    print("registered_features=" + ",".join(known_features()))
    try:
        registry = TemplateRegistry(prompts_root).load_all()
    except PromptTemplateError as exc:
        print(f"FAILED {exc}")
        return 1
    for template_id in registry.ids():
        latest = registry.get(template_id)
        versions = ",".join(f"v{v}" for v in registry.versions(template_id))
        print(
            f"OK {template_id} versions={versions} latest=v{latest.version} "
            f"feature_code={latest.header.feature_code} "
            f"variables={len(latest.header.variables)} partials={len(latest.header.partials)}"
        )
    print(f"summary templates={len(registry.ids())} all_valid=true")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
