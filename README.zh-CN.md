# Ren'Py 剧情翻译 Skill

**仓库名称：** `renpy-story-translation-skill`

[English](README.md)

**仓库简介（350 字以内）：** 面向 Codex 的 Ren'Py 剧情翻译 skill，可直接从原始 `.rpy` 脚本导出玩家可见叙事文本，保留代码、标签、变量、文本标记和资源路径，并生成可审计 JSONL，交给用户自己的翻译模型处理。

Ren'Py 剧情翻译 Skill 用于把 Ren'Py 视觉小说脚本整理成安全、可审计的翻译单元。它不翻译代码，也不依赖完整剧情提取文本；它从原始 `.rpy` 文件学习项目规则，导出紧凑 JSONL 给外部翻译器，审计返回译文，再把译文应用到可复查的 `.rpy` overlay 中。

## 适用场景

当你想翻译 Ren'Py 项目的剧情内容，但又需要保持脚本结构安全时，使用这个仓库：

- 对话、旁白、内心想法、菜单选项和已配置的消息 helper
- 每条文本保留源文件、行号、标签和说话人提示
- 可拆成小批次交给你自己的本地或远程模型
- 检查 `[变量]`、`{tag}`、转义文本和代码式 token 是否被破坏
- 生成翻译后的 `.rpy` overlay，原始脚本在复查前保持不变

## 重要注意事项

- 从原始 `.rpy` 文件工作。如果项目只有 `.rpyc`，先反编译。
- 不要翻译标签、说话人 key、Python/Ren'Py 语法、文件名、资源路径、变量或文本标记。
- 不要导出每一个引号字符串。先学习项目规则，排除代码常量、UI 元数据、调试文本、图库数据和资源路径。
- 应先审计翻译 JSONL，再应用到 `.rpy` overlay。
- 遵守版权、平台条款和源材料许可证。

## 会随使用演化的 Skill 同步

这个 skill 设计为会随着真实翻译任务继续演化。从 Git checkout 使用它之前，Codex 应先 fetch 配置好的远端，并在安全时集成远端更新。每次翻译任务或 skill 修改结束后，应把通用的新经验、翻译安全规则、helper 模式、术语偏好和审计检查写回 skill，验证后生成简洁提交信息，并推送到配置好的远端。

fork 可以独立演化。你的 fork 可以逐渐吸收你自己的翻译模型、项目类型、术语选择、helper 函数和质量门槛，同时保留共享的基础工作流。

## 推荐仓库结构

```text
renpy-story-translation-skill/
|-- README.md
|-- README.zh-CN.md
|-- SKILL.md
|-- agents/
|   `-- openai.yaml
|-- scripts/
|   `-- renpy_translation_units.py
`-- references/
    `-- translator_contract.md
```

目录说明：

- `SKILL.md`：Codex skill 的核心说明文件。
- `agents/openai.yaml`：面向界面的 skill 元数据。
- `scripts/`：扫描、导出、分批、审计和应用翻译单元的确定性辅助脚本。
- `references/`：翻译器契约、prompt 和 schema 细节，只有需要时加载。

## 工作流程

### 1. 扫描

```bash
python scripts/renpy_translation_units.py scan --source-dir /path/to/game --output work/translation_scan.json
```

导出前先复查扫描结果。如果项目有自定义 helper 或需要包含 screen text，应补充项目规则。

### 2. 导出翻译单元

```bash
python scripts/renpy_translation_units.py export --source-dir /path/to/game --output-jsonl work/translation_units.jsonl
```

导出结果是 JSONL，包含源文件、行号、标签、说话人提示、原文、替换位置和保留规则。

### 3. 分批交给翻译器

```bash
python scripts/renpy_translation_units.py batch --input-jsonl work/translation_units.jsonl --output-dir work/batches --max-source-chars 12000
```

按 `references/translator_contract.md` 的契约把批次交给你自己的翻译模型。翻译器只应填写 `translation` 字段。

### 4. 审计并应用

```bash
python scripts/renpy_translation_units.py audit --translations-jsonl work/translated_units.jsonl
python scripts/renpy_translation_units.py apply --source-dir /path/to/game --translations-jsonl work/translated_units.jsonl --output-dir work/translated_rpy
```

应用步骤拒绝原地修改，会生成可复查的翻译后 `.rpy` overlay。
