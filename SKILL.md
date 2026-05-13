---
name: translate-renpy-story
description: Use when translating player-visible Ren'Py narrative text from original .rpy files while preserving code, labels, variables, tags, interpolation, and project-specific text rules.
---

# Translate Ren'Py Story

## Core Rule

Work from original `.rpy` files. Do not depend on a previously extracted full story text, merged script, OCR dump, or manually copied dialogue file. If the project only has `.rpyc`, decompile to `.rpy` first, then use the `.rpy` files as the source of truth.

Translate only player-visible narrative text. Never translate Ren'Py code, labels, variable names, speaker keys, asset paths, filenames, transforms, screen structure, Python expressions, interpolation markers such as `[playerName]`, or text tags such as `{i}` and `{/i}`.

## Repository Sync Rule

When this skill package is a Git checkout, keep it self-updating and fork-aware.

- Before using the skill for a project or editing the skill itself, fetch the configured remote. If the working tree is clean and the remote default branch is ahead, fast-forward or rebase onto it before continuing. If local uncommitted changes exist, do not overwrite them; inspect whether they are current user work, stash only when safe, then integrate remote changes without losing local edits.
- If the pre-use pull changes `SKILL.md`, bundled scripts, translator contracts, or README files that affect the current task, re-read the changed files before continuing.
- After each translation task or skill-edit request, add reusable lessons, project-specific translator safety rules, new helper patterns, audit checks, or user preferences to the skill when they generalize beyond one project.
- Validate changed skill files and bundled scripts, fetch/pull again, resolve conflicts by preserving both remote improvements and newly learned local guidance, commit with a concise generated message, and push to the configured remote.
- For the official repository, use the repository name `renpy-story-translation-skill`. For forks, push to that checkout's `origin` unless the user explicitly configures another remote.
- If network or authentication blocks fetch/pull/push, finish the local task when possible, leave the repository in a clean or clearly documented state, and report exactly which sync step is still pending.

## Workflow

1. Locate source `.rpy` files.
   - Use the game script root such as `game/`, `assets/x-game/`, or another decompiled script directory.
   - Exclude `tl/` translation folders, Ren'Py engine/common scripts, generated outputs, caches, and unrelated support folders unless project rules prove they contain story-visible text.
   - If `.rpy` files are missing, decompile first with the available project tooling; this skill starts after readable `.rpy` files exist.
   - For Android APK extraction layouts that expose game scripts as `assets/x-game/*.rpyc`, `python -m rpycdec decompile <x-game-dir> --output <decompiled-dir>` is a practical fallback when no project-specific decompiler is present.

2. Learn project-specific translation rules before exporting text.
   - Inspect character definitions, narrator usage, protagonist name variables, thought speakers, `what_prefix`/`what_suffix`, `extend`, `menu`, centered text, phone/message helpers, and screen text that is actually story-visible.
   - Identify non-story strings: asset paths, audio/image filenames, gallery metadata, replay setup, debug text, contact lists, preferences, code constants, and UI-only labels.
   - Decide whether to include screen `text` statements and custom helper call arguments. Do not translate every quoted string.
   - Write a small project rules JSON when the defaults are not enough, especially for custom call helpers such as message systems.

3. Export translation units from `.rpy`.
   - Use the bundled script when possible:

```bash
python <skill-dir>/scripts/renpy_translation_units.py scan --source-dir <script-dir> --output <work-dir>/translation_scan.json
python <skill-dir>/scripts/renpy_translation_units.py export --source-dir <script-dir> --output-jsonl <work-dir>/translation_units.jsonl
```

   - The JSONL export is a translation-unit list, not a complete story extraction. It stores file, line, label, speaker/mode hints, source string, preserve-token constraints, and replacement spans.
   - If custom rules are needed, pass `--rules <rules.json>`.

4. Hand the units to the user's translator.
   - Use the contract in `references/translator_contract.md`.
   - The translator may call the user's own local or remote model. Keep cost down by sending compact JSONL batches, not full scripts or full story dumps.
   - Preserve `id`, `source`, file metadata, `[variables]`, `{tags}`, escaped characters, and any untranslated code-like tokens. Fill `translation` only.
   - Keep spoken dialogue and inner thoughts distinct in the prompt context. Thought-mode lines can be translated naturally, but must not lose their thought status in metadata.
   - For models that repeatedly translate placeholders such as `[sister]` or `{i}`, temporarily mask preservation tokens before the model call and restore them before audit; never trust prompting alone when audit shows systematic token drift.

5. Audit translated JSONL before applying.

```bash
python <skill-dir>/scripts/renpy_translation_units.py audit --translations-jsonl <work-dir>/translated_units.jsonl
```

   - Fix missing translations, placeholder/tag mismatches, raw newlines, accidental code translation, or translator-added commentary.
   - Do not apply translations until this audit passes or all remaining warnings are intentionally accepted.

6. Apply translations as `.rpy` overlays.

```bash
python <skill-dir>/scripts/renpy_translation_units.py apply --source-dir <script-dir> --translations-jsonl <work-dir>/translated_units.jsonl --output-dir <work-dir>/translated_rpy
```

   - The apply step writes translated `.rpy` copies under the output directory and replaces only audited string literal contents.
   - It refuses in-place application. Keep original scripts unchanged until the overlay is reviewed or tested.
   - If the project already uses official Ren'Py `tl/<language>/` files and the user wants that format, use the same exported unit/rules/audit discipline but fill the existing `old`/`new` translation entries instead of patching source copies.

7. Verify in context.
   - Search translated overlays for leaked English, broken `[variables]`, missing `{tags}`, resource-like translated strings, and translator commentary.
   - If Ren'Py SDK or project build tooling is available, run the game's compile/check path before delivery.
   - Inspect samples from dialogue, thoughts, menus, messages, and any custom helper type included by the rules.
   - For Android APK extraction layouts, compile translated `.rpy` files with the matching Ren'Py SDK before repackaging. Replace only the game `.rpyc` entries under `assets/x-game/`, remove stale script-analysis cache entries such as `assets/x-game/x-cache/x-bytecode-*.rpyb`, `x-pyanalysis.rpyb`, and `x-screens.rpyb`, then zipalign and sign the APK with `apksigner`. Verify the final APK by comparing packaged `.rpyc` hashes against the compiled outputs, running `apksigner verify`, and decompiling at least a small sample from the signed APK to confirm translated text is present.

## Bundled Resources

- `scripts/renpy_translation_units.py`: scans `.rpy` files, exports translation-unit JSONL, batches units, audits translated JSONL, and applies translated strings into `.rpy` overlay files.
- `references/translator_contract.md`: JSONL schema, translator prompt contract, batching guidance, and required preservation rules for external model translators.

## Documentation Notes

- Public documentation should present this as a Codex skill/workflow rather than a standalone game translator application.
- Use the repository name `renpy-story-translation-skill`.
- Include both English and Simplified Chinese README files when publishing.
- Keep repository descriptions under 350 characters in each language and focus on the use case: translating player-visible Ren'Py narrative text from `.rpy` while preserving code.
- Explain that forks can evolve independently as each user's translator model, project patterns, terminology preferences, helper functions, and audit standards are learned and synced back to their own repository.

## Common Mistakes

- Translating every quoted string in `.rpy`; many are paths, code constants, UI metadata, or unreachable debug text.
- Sending a full extracted story to the translator and then trying to align it back to code. Use source-location units instead.
- Letting the translator change `[playerName]`, `[name!u]`, `{i}`, `{w}`, `{p}`, or `%%`-style formatting.
- Flattening thought speakers into ordinary speech; keep the metadata and prompt context.
- Applying translations directly over the original project before audit and review.
