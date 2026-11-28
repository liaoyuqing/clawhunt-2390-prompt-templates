# promptkit · 运营辅助提示词模板加载器

一套「模板文件即配置」的提示词工程骨架：模板以 Markdown 落在仓库里，YAML 头部声明变量与片段，加载时做四项严格校验，渲染时在 Jinja2 沙箱里跑，用户输入一律包进分隔块，输出固定为 `[system, user]` 两条消息。

- 语言与运行时：Python 3.11+（实测 3.11.9）
- 依赖只有两个：`jinja2>=3.1`（实测 3.1.5）、`PyYAML>=6.0`（实测 6.0.4）
- 不需要什么：不需要数据库、不需要网络、不需要任何模型服务或密钥；全部用例都在本机内存里跑完
- 用例：**60 条**，`pytest -q` 末行 `60 passed`，退出码 0

## 1. 目录结构

```text
prompts/
  ops/
    weekly_digest/
      v1.md                 运营周报模板 v1（示例模板）
      v2.md                 同一 template_id 的 v2（证明版本递增与演进方式）
    campaign_copy/
      v1.md                 活动邀约文案模板
  partials/
    brand_voice.md          共享片段一：语气与极限词禁用表
    safety_rules.md         共享片段二：安全边界（不编造、不算钱、待确认、进复核队列）
promptkit/
  errors.py                 错误族（每个错误一个稳定错误码）
  features.py               运营辅助已登记功能码白名单
  frontmatter.py            YAML 头部解析：键白名单 + 类型 + 命名正则
  validate.py               四项校验（含 Jinja2 AST 变量提取）
  wrap.py                   分隔块包裹与 max_len 截断
  render.py                 沙箱环境构造与 [system, user] 组装
  loader.py                 目录扫描、版本索引、版本单调性
  brandvoice.py             极限词检测函数
examples/                   故意坏的模板，每个目录一个失败场景
tests/                      60 条用例，九个文件
scripts/                    check_templates.py / render_demo.py / record_checks.py
docs/checks/                机器可读的运行证据（每次重录覆盖）
docs/render-sample.md       三个模板的真实渲染结果
```

## 2. 安装、运行、测试（逐条命令与预期输出）

全部命令在仓库根目录执行。

1) 建虚拟环境并装依赖

```bash
python -m venv .venv
.venv/Scripts/activate      # Windows；Linux 与 macOS 用 source .venv/bin/activate
python -m pip install -r requirements.txt
```

预期：出现 `Successfully installed`，行内包含 Jinja2、MarkupSafe、PyYAML、pytest 四个包名。

2) 跑全部用例

```bash
python -m pytest -q
```

预期末行：`60 passed`，退出码 0，耗时约 0.2 秒。

3) 跑本地模板校验（加载全部模板并打印索引）

```bash
python scripts/check_templates.py
```

预期输出（实测原文）：

```text
prompts_root=.../prompts
registered_features=ops.campaign_copy,ops.event_summary,ops.review_queue_digest,ops.visit_brief,ops.weekly_digest
OK campaign_copy versions=v1 latest=v1 feature_code=ops.campaign_copy variables=3 partials=2
OK weekly_digest versions=v1,v2 latest=v2 feature_code=ops.weekly_digest variables=5 partials=2
summary templates=2 all_valid=true
```

任何一个模板不合规时，这里会打印一行 `FAILED [错误码] template_id: 说明` 并以退出码 1 结束——可以直接当 CI 的准入门禁用。

4) 渲染样例并落盘

```bash
python scripts/render_demo.py
```

预期：`wrote docs/render-sample.md lines=61`。打开该文件可看到三个模板各自的 `[system, user]` 全文与长度统计。

5) 重录全部证据日志

```bash
python scripts/record_checks.py
```

预期：`checks written to docs/checks` 加一行 JSON（`quiet_exit` 0、`verbose_exit` 0、`passed_lines` 与用例数一致、python 版本）。它会把 `docs/checks/` 下的 pytest 日志、junit XML 与四条 AC 的证据一并重算覆盖，**数字由脚本现算，不手写**。
## 3. 模板编写规范（本单重点交付物）

### 3.1 文件位置

```text
prompts/ops/<template_id>/v<version>.md
```

- 目录名必须等于头部里的 `template_id`，文件名必须等于 `v<version>.md` 且与头部的 `version` 一致，三者任一处不一致都在加载期报错。
- 一个 `template_id` 目录下可以有多个版本文件，版本号必须**严格递增**：`v1`、`v2`、`v3`…… 缺号允许（`v1` 与 `v3` 共存合法），重复与回退不允许。
- 取用时不指定版本即取最高版本（线上默认行为），需要回滚旧文案就显式指定版本。

### 3.2 YAML 头部字段（白名单）

```yaml
---
template_id: weekly_digest        # ^[a-z][a-z0-9_]{2,40}$，必须与目录名一致
version: 1                        # 正整数，必须与文件名一致
feature_code: ops.weekly_digest   # 必须在 features.py 的白名单里
schema_id: ops.weekly_digest.v1   # 可空，给下游结构化解析用
variables:
  - name: week_label              # ^[a-z][a-z0-9_]{0,40}$
    type: string                  # string / number / boolean / list_string
    required: true
    max_len: 40                   # 仅 string 有效，正整数
partials:                         # 可空，引用 partials/ 下的文件名（不写 .md）
  - brand_voice
  - safety_rules
---
```

- **头部出现白名单以外的键 → 加载报错**，不做静默忽略。拼错的键（例如把 `partials` 写成 `partial`）不会悄悄失效。
- **必填键**是 `template_id`、`version`、`feature_code`、`variables` 四个；`schema_id` 与 `partials` 可省略。
- `max_len` 只对 `string` 有意义；给 `number` 写 `max_len` 会报错，避免「以为截断了其实没截」。
- 变量名一律小写下划线，不用驼峰、不用连字符、不用中文。

### 3.3 正文写法

正文就是 Jinja2 模板，但只用**展示型**语法：

- 允许：`{{ var }}`、`{% if var %}`、`{% for x in xs %}`、`{% block system %}`。
- 不允许：自定义过滤器、导入其它模板、访问对象私有属性（沙箱会拦）。
- `{% block system %}` 里的内容会进入 system 消息，其余正文进入 user 消息。

### 3.4 共享片段怎么用

在头部 `partials` 里按顺序列出，渲染时**按声明顺序**把片段全文拼到 system 消息最前面，然后是 `{% block system %}` 的内容。

- `brand_voice`：语气与称谓约束（称「会员企业」、不用极限词），附一张极限词表与检测函数。
- `safety_rules`：安全边界（不编造数据与机构、AI 不计算金额、不确定写「待确认」、输出只作为草稿进入复核队列）。

两个片段都是 Markdown 全文拼入，所以**片段的每一句都直接对模型生效**；改片段等于改全部引用它的模板，改完必须重跑用例（`tests/test_render.py` 里有一条断言 system 消息逐字包含 `safety_rules.md` 全文）。

### 3.5 版本升级流程

1. 复制 `v<n>.md` 为 `v<n+1>.md`，把头部 `version` 改掉，`schema_id` 里的版本号跟着改。
2. 只增不改已发布版本的语义：新版本可以加变量（记得 `required: false`，或给模板加默认分支），不要删已发布的变量名，否则旧调用方会拿到 `unexpected_variable`。
3. 跑 `python scripts/check_templates.py`，必须 `all_valid=true`。
4. 跑 `python -m pytest -q`，必须全绿；再跑 `python scripts/render_demo.py`，人眼过一遍 `docs/render-sample.md`。
5. 提交时同时提交模板与用例改动；只改模板不改用例会被评审打回。

### 3.6 变量值怎么进模板（分隔块）

调用方给的每个 `string` 变量都会被包成三行：

```text
<<<INPUT week_label>>>
第 12 周
<<<END>>>
```

这样模型能分清「这是用户给的数据」还是「这是模板里的指令」。值里如果自带 `<<<` 或 `>>>`，会先被整体替换成全角的 `‹‹‹` 与 `›››`——替换结果里不存在任何三连 ASCII 尖括号，所以既不能提前闭合分隔块，也拼不出新的伪造标记。每一次替换都记进 `WrappedInputs.neutralizations`（名字 + 原始开启数 + 原始闭合数），可以逐条复核。

`number`、`boolean`、`list_string` 保持原生类型，不包块：它们要参与 `{% if %}` 与 `{% for %}` 的判断，包成字符串会改变语义。代价是它们绕过了分隔块，所以这三类值必须先过类型门：`number` 只收 `int`/`float`（排除 `bool`，Python 里布尔是整数的子类），`boolean` 只收 `bool`，`list_string` 只收字符串序列且逐元素检查。任何一处不符直接抛 `VariableTypeError`，不做「当字符串处理」的兜底——自由文本因此无法从这几条路径溜进模板。

### 3.7 常见错误码对照表

| 错误码 | 异常类 | 触发条件 | 怎么改 |
| --- | --- | --- | --- |
| `frontmatter_invalid` | `FrontmatterError` | 头部不是合法 YAML、出现未知键、缺必填键、类型不对、命名不合正则 | 按 3.2 的白名单逐字段核对 |
| `template_load_failed` | `TemplateLoadError` | 文件不存在、文件名不是 `v<n>.md`、目录名与 `template_id` 不一致、正文不是合法 Jinja2 | 按 3.1 摆正路径与文件名 |
| `unused_variable` | `UnusedVariableError` | 头部声明了但正文一次没用 | 删掉该声明，或在正文里真正用上 |
| `undeclared_variable` | `UndeclaredVariableError` | 正文引用了头部没声明的变量（含 `{% if %}` 里的引用） | 补声明，或删掉引用 |
| `version_order` | `VersionOrderError` | 同目录版本重复或回退、文件名与头部版本不一致 | 重排版本号，见 3.5 |
| `unknown_feature` | `UnknownFeatureError` | `feature_code` 不在白名单 | 先在 `features.py` 登记功能码，再写模板 |
| `missing_variable` | `MissingVariableError` | 渲染时缺必填变量，或该变量在表达式里被当成未定义使用 | 调用方补齐变量值 |
| `unexpected_variable` | `UnexpectedVariableError` | 调用方给了模板里没声明的变量值（多为名字拼错） | 对照头部 `variables` 改调用方 |
| `partial_missing` | `PartialNotFoundError` | `partials` 里声明的片段在 `prompts/partials/` 下找不到 | 补文件或改名字 |
| `variable_type` | `VariableTypeError` | 变量值类型与头部声明不符（`number` 收到字符串、`boolean` 收到整数、`list_string` 含非字符串元素等） | 调用方按声明类型传值，不做隐式转换 |
| `block_integrity` | `BlockIntegrityError` | 渲染结果的分隔块不成对：孤儿闭合标记、嵌套块、未闭合块 | 检查模板正文有没有手写分隔标记，或值是否越出了自己的块 |

所有异常都继承 `PromptTemplateError`，带 `code` 与 `template_id` 两个属性，`str(exc)` 形如 `[undeclared_variable] undeclared_var: body references variables missing from the front matter: missing_owner`——**错误信息里一定带定位信息**，复核队列可以直接把它原样贴给运营人员。
## 4. 关键实现片段

### 4.1 用 Jinja2 语法树判断「正文用了哪些变量」

不用正则扫 `{{...}}`：正则漏掉 `{% if owner_note %}` 这类条件引用，也分不清 `{% for item in rows %}` 里的 `item` 是循环局部变量。这里按 AST 的作用域遍历，循环目标与宏参数视为局部绑定：

```python
def _collect(node, bound: set[str], out: set[str]) -> None:
    """带作用域地遍历语法树：循环目标、宏参数、set 目标都是局部绑定。"""
    if isinstance(node, nodes.For):
        _collect(node.iter, bound, out)
        local = bound | _target_names(node.target)
        for child in list(node.body) + list(node.else_):
            _collect(child, local, out)
        return
    if isinstance(node, nodes.Name):
        if node.ctx == "load" and node.name not in bound and node.name not in JINJA_IMPLICIT_NAMES:
            out.add(node.name)
        return
    for child in node.iter_child_nodes():
        _collect(child, bound, out)
```

`referenced_names(body)` 就是先 `env.parse(body)`，再以空作用域调用 `_collect`，返回排序后的名字元组。校验①看到 `set(declared) - set(used)` 非空就抛 `UnusedVariableError`；校验②看到 `set(used) - set(declared)` 非空就抛 `UndeclaredVariableError`。

### 4.2 分隔块包裹、类型门与截断

```python
INPUT_OPEN = "<<<INPUT {name}>>>"
INPUT_CLOSE = "<<<END>>>"

# 转义后逐处替换：把 ASCII 尖括号换成全角符号，保证结果里不再出现任何三连尖括号。
NEUTRAL_OPEN = "‹‹‹"
NEUTRAL_CLOSE = "›››"


def neutralize_delimiters(value: str) -> str:
    """把值里自带的开启/闭合标记换成不会与分隔块混淆的全角符号。"""
    return value.replace("<<<", NEUTRAL_OPEN).replace(">>>", NEUTRAL_CLOSE)


def coerce_value(spec: VariableSpec, value: Any) -> Any:
    """按声明类型做严格转换；类型不符直接抛错，不做兜底。"""
    if spec.type == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise VariableTypeError(spec.name, "number", type(value).__name__)
        return value
    if spec.type == "boolean":
        if not isinstance(value, bool):
            raise VariableTypeError(spec.name, "boolean", type(value).__name__)
        return value
    if spec.type == "list_string":
        if not isinstance(value, (list, tuple)):
            raise VariableTypeError(spec.name, "list_string", type(value).__name__)
        for item in value:
            if not isinstance(item, str):
                raise VariableTypeError(spec.name, "list_string", type(item).__name__)
        return [neutralize_delimiters(item) for item in value]
    if not isinstance(value, str):
        raise VariableTypeError(spec.name, "string", type(value).__name__)
    return value


def truncate(name: str, value: str, max_len: int | None) -> tuple[str, Truncation | None]:
    """按 max_len 截断。不加省略号：标记会污染原文，截断事实记在 Truncation 里。"""
    if max_len is None or len(value) <= max_len:
        return value, None
    return value[:max_len], Truncation(name=name, original_len=len(value), applied_max_len=max_len)
```

`prepare_inputs()` 遍历头部声明的变量，顺序固定为「查漏 → 类型门 → 记标记数 → 截断 → 包裹」：

1. 必填缺失抛 `MissingVariableError`，多给未声明变量抛 `UnexpectedVariableError`（名字都进消息）。
2. `coerce_value()` 过类型门，任何不符抛 `VariableTypeError`——这一步是绕过分隔块的 `number`、`boolean`、`list_string` 的唯一把关点。
3. 标记计数取自**转义前**的原始值（转义后必然归零，计数才有核验意义），记进 `Neutralization(name, open_markers, close_markers)`。
4. `string` 类型先 `truncate` 再 `wrap_value`，截断记录进 `WrappedInputs.truncations`；其余类型原样传。

所以「值里塞 `<<<END>>>`」这种输入走完流水线后，块内不存在任何三连 ASCII 尖括号，而日志里能查到它本来塞了几个。

### 4.3 渲染结果的自查：块结构必须成对

只靠转义还不够——模板正文自己也可能写坏分隔块，或者某个值以意料之外的方式进入 `user` 消息。因此 `render_template()` 在返回前对两条消息各跑一次结构自查：

```python
def check_block_integrity(text: str, *, template_id: str | None = None) -> int:
    """分隔块必须成对、按序、不嵌套；返回成对块数，否则抛 BlockIntegrityError。"""
    depth = 0
    pairs = 0
    cursor = 0
    while cursor < len(text):
        open_at = text.find("<<<INPUT ", cursor)
        close_at = text.find(INPUT_CLOSE, cursor)
        if open_at == -1 and close_at == -1:
            break
        if open_at != -1 and (close_at == -1 or open_at < close_at):
            if depth != 0:
                raise BlockIntegrityError("nested delimiter block: an input block opened before the previous one closed", template_id=template_id)
            depth = 1
            cursor = open_at + len("<<<INPUT ")
        else:
            if depth == 0:
                raise BlockIntegrityError("orphan close marker: <<<END>>> appears before any <<<INPUT name>>>", template_id=template_id)
            depth = 0
            pairs += 1
            cursor = close_at + len(INPUT_CLOSE)
    if depth != 0:
        raise BlockIntegrityError("unclosed delimiter block: an input block was never closed", template_id=template_id)
    return pairs
```

三种坏形状各有独立消息（孤儿闭合、嵌套、未闭合），都带 `template_id`，也都有对应用例。这条自查是「无论模板怎么写、无论值怎么来，出去的文本块结构一定自洽」的最后一道闸。

### 4.4 沙箱环境构造与异常翻译

```python
def build_environment(partials_dir: str | Path) -> SandboxedEnvironment:
    """构造沙箱环境：禁止属性穿透到危险对象，未定义变量一律抛错。"""
    env = SandboxedEnvironment(
        loader=FileSystemLoader(str(partials_dir)),
        undefined=StrictUndefined,
        autoescape=False,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=False,
    )
    return env

def _render_source(env, source, context, header) -> str:
    try:
        template = env.from_string(source)
        return template.render(**context)
    except UndefinedError as exc:
        match = UNDEFINED_NAME_RE.search(str(exc))
        name = match.group(1) if match else "<unknown>"
        raise MissingVariableError(name, template_id=header.template_id, cause=str(exc)) from exc
    except SecurityError as exc:
        raise TemplateLoadError(f"sandbox blocked template behaviour: {exc}") from exc
```

`StrictUndefined` 抛的是 `UndefinedError`，我们用一条正则在原文里抓出变量名（匹配单引号括起来的名字，后接 is undefined），翻成 `MissingVariableError`——对外只有一套错误族，调用方不必同时处理 Jinja2 异常。

### 4.5 system 消息怎么拼

```python
system_parts = [text for _name, text in load_partial_texts(partials_dir, header.partials)]
if system_source:
    rendered_system = _render_source(env, system_source, prepared.values, header).strip("\n")
    if rendered_system:
        system_parts.append(rendered_system)
system_text = "\n\n".join(part for part in system_parts if part)
```

顺序固定：`partials` 按头部声明顺序（`brand_voice` 在前、`safety_rules` 在后），然后才是模板自己的 `{% block system %}`。

## 5. 证据文件

| 文件 | 内容 |
| --- | --- |
| `docs/checks/pytest-quiet.log` | `pytest -q` 原文，末行 `60 passed` |
| `docs/checks/pytest-verbose.log` | `pytest -v` 原文，60 行 `PASSED` |
| `docs/checks/pytest-junit.xml` | junit XML，供 CI 消费 |
| `docs/checks/pytest-summary.json` | 退出码、PASSED 行数、Python 版本 |
| `docs/checks/ac1-undeclared.log` | 加载 `examples/undeclared_var/v1.md` 的失败原文与变量名断言结果 |
| `docs/checks/ac2-missing.log` | 缺必填变量的失败原文 + 变量给齐后的成功对照 |
| `docs/checks/ac3-truncate.log` | 200 字输入、`max_len=40` 的截断与块内断言，含 40 字反向对照 |
| `docs/checks/ac4-safety.log` | system 消息是否逐字包含 `safety_rules.md` 全文，含去掉片段的对照 |
| `docs/checks/registry-index.log` | 两个模板的版本、功能码、变量数、片段数 |
| `docs/checks/brand-voice-lint.log` | 渲染结果过极限词检测的结果 |
| `docs/render-sample.md` | 三个模板的真实 `[system, user]` 全文 |

## 6. 数据与合规

仓库内所有样例变量都是虚构值：会员企业用「甲、乙、丙」代号，机构名一律写「虚构机构乙」，数字是编造的样例值。仓库不含任何真实企业名、个人信息、访问令牌或连接串；运行不需要任何外部服务授权。
