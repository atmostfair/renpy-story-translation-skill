# Ren'Py Story Translation Skill

**Repository name:** `renpy-story-translation-skill`

[简体中文](README.zh-CN.md)

**Repository description (<=350 chars):** Codex skill for translating player-visible Ren'Py narrative text directly from original `.rpy` scripts, preserving code, labels, variables, tags, and file paths while exporting auditable JSONL units for a user-owned translator model.

Ren'Py Story Translation Skill is a Codex skill package for preparing safe, auditable translation units from Ren'Py visual novel scripts. It does not translate code and does not require a full extracted story text. It works from original `.rpy` files, learns project-specific text rules, exports compact JSONL units for an external translator, audits the returned translations, and applies translated strings into reviewable `.rpy` overlays.

## What This Is For

Use this repository when you want to translate narrative content in a Ren'Py project while keeping scripts structurally safe:

- dialogue, narration, thoughts, menu choices, and configured message helpers
- source-location tracking for every exported string
- compact batches for a local or remote model that you own
- preservation checks for `[variables]`, `{tags}`, escaped text, and code-like tokens
- translated `.rpy` overlay files that keep original scripts unchanged until review

## Important Notes

- Work from original `.rpy` files. If a project only has `.rpyc`, decompile first.
- Do not translate labels, speaker keys, Python/Ren'Py syntax, filenames, asset paths, variables, or text tags.
- Do not export every quoted string. Learn project rules first and exclude code constants, UI metadata, debug text, gallery data, and resource paths.
- Audit translated JSONL before applying it.
- Respect copyright, platform terms, and the license of the source material.

## Self-Evolving Skill Sync

This skill is intended to evolve with real translation work. Before using the skill from a Git checkout, Codex should fetch the configured remote and integrate remote updates when it is safe to do so. After each translation task or skill-edit request, broadly reusable lessons, translator safety rules, helper patterns, terminology preferences, and audit checks should be written back to the skill, validated, committed with a concise generated message, and pushed to the configured remote.

Forks are expected to diverge constructively. A fork can gradually reflect its owner's preferred translation model, project types, terminology choices, helper functions, and quality gates while retaining the shared workflow structure.

## Recommended Repository Layout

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

Directory roles:

- `SKILL.md`: core Codex skill instructions.
- `agents/openai.yaml`: UI-facing skill metadata.
- `scripts/`: deterministic helpers for scanning, exporting, batching, auditing, and applying translation units.
- `references/`: translator contracts and detailed prompt/schema guidance loaded only when needed.

## Workflow

### 1. Scan

```bash
python scripts/renpy_translation_units.py scan --source-dir /path/to/game --output work/translation_scan.json
```

Review the scan report before exporting. Add project rules when custom helpers or screen text need special handling.

### 2. Export Units

```bash
python scripts/renpy_translation_units.py export --source-dir /path/to/game --output-jsonl work/translation_units.jsonl
```

The export is JSONL with source file, line, label, speaker hints, source string, replacement span, and preservation constraints.

### 3. Batch For Translator

```bash
python scripts/renpy_translation_units.py batch --input-jsonl work/translation_units.jsonl --output-dir work/batches --max-source-chars 12000
```

Send batches to your own translator model using the contract in `references/translator_contract.md`. The translator should fill only the `translation` field.

### 4. Audit And Apply

```bash
python scripts/renpy_translation_units.py audit --translations-jsonl work/translated_units.jsonl
python scripts/renpy_translation_units.py apply --source-dir /path/to/game --translations-jsonl work/translated_units.jsonl --output-dir work/translated_rpy
```

The apply step refuses in-place modification and writes translated `.rpy` overlay files for review.
