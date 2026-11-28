# 故意坏的模板（反面样例）

每个子目录是一个**必须失败**的加载场景，用例在 `tests/test_validate.py` 与 `tests/test_loader.py` 里逐条断言失败类型与报错文本。它们只用于测试，不会被 `TemplateRegistry` 扫描（注册表只扫 `prompts/ops/`）。

| 目录 | 头部与正文的问题 | 期望异常 | 报错里必须出现 |
| --- | --- | --- | --- |
| `undeclared_var/v1.md` | 正文写了 `{{ missing_owner }}`，头部 `variables` 里没有它 | `UndeclaredVariableError` | `missing_owner` |
| `unused_var/v1.md` | 头部声明了 `sponsor_name`，正文一次没引用 | `UnusedVariableError` | `sponsor_name` |
| `unknown_feature/v1.md` | `feature_code: ops.payroll_export` 不在白名单 | `UnknownFeatureError` | `ops.payroll_export` 与已登记功能码 |
| `version_regress/` | `v2.md` 里的头部仍写 `version: 1`（与 `v1.md` 重复、且与文件名不一致） | `VersionOrderError` | `file name says v2` |

这四个目录覆盖了需求里点名的三类加载期错误（未声明变量、未使用变量、版本非递增、功能码未登记），并且每一个都对应一条独立用例，不会出现「四个场景共用一条断言」的假覆盖。

`examples/version_regress/` 用两个文件表达「重复版本」：`v1.md` 声明 `version: 1`，`v2.md` 也声明 `version: 1`。单独加载 `v2.md` 时先撞上「文件名与声明不一致」，整个目录交给注册表时先撞上「重复版本」——两条路径在 `tests/test_validate.py` 里各有一条用例。
