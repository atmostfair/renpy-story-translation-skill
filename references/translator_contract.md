# Translator Contract

Use this contract when handing Ren'Py translation units to an external translator backed by the user's own model.

## Input JSONL

Each line is one JSON object:

```json
{
  "id": "rpy_0123456789abcdef",
  "file": "script.rpy",
  "line": 120,
  "kind": "dialogue",
  "speaker": "mc",
  "label": "start",
  "source": "Hello, [playerName].",
  "translation": "",
  "constraints": {
    "preserve_tokens": ["[playerName]"],
    "do_not_translate": "Ren'Py code, labels, variables, speaker keys, file paths, text tags, and bracket interpolation."
  }
}
```

## Required Output

Return JSONL with the same `id` and a filled `translation` field. Keeping all original metadata is preferred because it makes audit and apply steps simpler.

```json
{"id":"rpy_0123456789abcdef","translation":"你好，[playerName]。"}
```

## Translator Prompt Rules

Tell the translator:

- Translate only the `source` field.
- Return JSONL only; do not add Markdown, explanations, comments, or summaries.
- Preserve every `[variable]`, `[name!u]`, `[expr.upper()]`, `{tag}`, `{/tag}`, `{w}`, `{p}`, `{nw}`, `%%`, and escaped Ren'Py control token exactly unless the project rules explicitly say otherwise.
- Do not translate speaker keys, labels, filenames, asset paths, Python/Ren'Py syntax, or metadata fields.
- Keep the intended mode: dialogue remains dialogue, narration remains narration, thoughts remain thoughts, choices remain choices.
- If a line cannot be translated safely, leave `translation` empty and add a separate `note` field.

## Cost Control

Use batches rather than sending the whole project:

```bash
python <skill-dir>/scripts/renpy_translation_units.py batch --input-jsonl work/translation_units.jsonl --output-dir work/batches --max-source-chars 12000
```

Each batch can be sent to the user's translator independently. Merge translated JSONL files by concatenating them, then run the audit command before applying.

## Quality Checks Before Apply

Run:

```bash
python <skill-dir>/scripts/renpy_translation_units.py audit --translations-jsonl work/translated_units.jsonl
```

The audit must pass before applying. It checks missing translations, duplicate ids, raw newlines, and mismatched Ren'Py placeholders/tags.
