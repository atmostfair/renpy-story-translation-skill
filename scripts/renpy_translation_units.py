#!/usr/bin/env python3
"""Prepare, audit, and apply Ren'Py story translation units.

This script works from original .rpy files. It exports only selected
player-visible string literals and applies translated text back into copied
.rpy overlays without translating Ren'Py code.
"""

from __future__ import annotations

import argparse
import ast
import collections
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


DEFAULT_RULES: Dict[str, Any] = {
    "exclude_path_parts": ["tl", ".git", "__pycache__"],
    "include_centered": True,
    "include_menu_choices": True,
    "include_screen_text": False,
    "custom_call_text_args": {
        "message_img": [1],
        "reply_message": [0],
        "Msg": [1],
        "msg": [1],
    },
    "resource_extensions": [
        ".png",
        ".jpg",
        ".jpeg",
        ".webp",
        ".gif",
        ".mp3",
        ".ogg",
        ".wav",
        ".webm",
        ".mp4",
        ".rpy",
        ".rpyc",
        ".ttf",
        ".otf",
    ],
}

CODE_PREFIXES = (
    "define ",
    "default ",
    "image ",
    "scene ",
    "show ",
    "hide ",
    "play ",
    "queue ",
    "voice ",
    "sound ",
    "music ",
    "jump ",
    "return",
    "if ",
    "elif ",
    "else:",
    "while ",
    "for ",
    "python",
    "init ",
    "$",
)

TRANSLATION_KEYS = ("translation", "translated", "target", "new")


def load_rules(path: Optional[Path]) -> Dict[str, Any]:
    rules = json.loads(json.dumps(DEFAULT_RULES))
    if path:
        with path.open("r", encoding="utf-8") as fh:
            override = json.load(fh)
        merge_dict(rules, override)
    return rules


def merge_dict(base: Dict[str, Any], override: Dict[str, Any]) -> None:
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            merge_dict(base[key], value)
        else:
            base[key] = value


def is_excluded(path: Path, root: Path, rules: Dict[str, Any]) -> bool:
    rel = path.relative_to(root)
    excluded = {part.lower() for part in rules.get("exclude_path_parts", [])}
    return any(part.lower() in excluded for part in rel.parts)


def iter_rpy_files(root: Path, rules: Dict[str, Any]) -> Iterable[Path]:
    for path in sorted(root.rglob("*.rpy")):
        if path.is_file() and not is_excluded(path, root, rules):
            yield path


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        return path.read_text(encoding="utf-8", errors="replace")


def line_indent(line: str) -> int:
    return len(line) - len(line.lstrip(" \t"))


def decode_literal(raw: str) -> str:
    try:
        value = ast.literal_eval(raw)
        return str(value)
    except Exception:
        stripped = raw
        while stripped and stripped[0] in "rRuUbBfF":
            stripped = stripped[1:]
        quote = stripped[:1]
        if quote in {"'", '"'} and stripped.endswith(quote):
            body = stripped[1:-1]
        else:
            body = stripped
        return (
            body.replace(r"\n", "\n")
            .replace(r"\t", "\t")
            .replace(r"\"", '"')
            .replace(r"\'", "'")
            .replace(r"\\", "\\")
        )


def find_string_spans(line: str) -> List[Dict[str, Any]]:
    spans: List[Dict[str, Any]] = []
    i = 0
    n = len(line)
    while i < n:
        prefix_start = i
        while i < n and line[i] in "rRuUbBfF":
            i += 1
        if i < n and line[i] in {"'", '"'}:
            if prefix_start > 0 and (line[prefix_start - 1].isalnum() or line[prefix_start - 1] == "_"):
                i += 1
                continue
            quote = line[i]
            literal_start = prefix_start
            content_start = i + 1
            j = content_start
            escaped = False
            while j < n:
                ch = line[j]
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == quote:
                    literal_end = j + 1
                    raw = line[literal_start:literal_end]
                    spans.append(
                        {
                            "literal_start": literal_start,
                            "literal_end": literal_end,
                            "content_start": content_start,
                            "content_end": j,
                            "quote": quote,
                            "raw": raw,
                            "text": decode_literal(raw),
                        }
                    )
                    i = literal_end
                    break
                j += 1
            else:
                i = content_start
        else:
            i = max(i + 1, prefix_start + 1)
    return spans


def is_resource_like(text: str, rules: Dict[str, Any]) -> bool:
    stripped = text.strip()
    lower = stripped.lower()
    exts = tuple(rules.get("resource_extensions", []))
    if lower.endswith(exts):
        return True
    if "/" in lower or "\\" in lower:
        suffix = Path(lower.replace("\\", "/")).suffix
        return suffix in exts
    return False


def placeholder_counter(text: str) -> collections.Counter[str]:
    items = re.findall(r"\[[^\]\n]+\]|\{[^}\n]+\}", text)
    return collections.Counter(items)


def make_id(rel: str, line_no: int, col: int, text: str) -> str:
    digest = hashlib.sha1(f"{rel}:{line_no}:{col}:{text}".encode("utf-8")).hexdigest()
    return f"rpy_{digest[:16]}"


def speaker_from_prefix(prefix: str) -> Optional[str]:
    if not prefix:
        return None
    first = prefix.split()[0]
    if re.match(r"^[A-Za-z_]\w*$", first):
        return first
    return None


def classify_statement(
    line: str,
    span: Dict[str, Any],
    in_menu: bool,
    rules: Dict[str, Any],
) -> Tuple[Optional[str], Optional[str]]:
    text = span["text"]
    if not text.strip():
        return None, None
    if is_resource_like(text, rules):
        return None, None

    before = line[: span["literal_start"]].strip()
    after = line[span["literal_end"] :].strip()
    lower_before = before.lower()

    if before.startswith("#"):
        return None, None
    if rules.get("include_menu_choices", True) and after.startswith(":") and (in_menu or not before):
        return "menu_choice", None
    if not before:
        return "narrator", None
    if before == "extend":
        return "extend", "extend"
    if before == "centered" and rules.get("include_centered", True):
        return "centered", None
    if rules.get("include_screen_text") and before.endswith("text"):
        return "screen_text", None
    if "=" in before or lower_before.startswith(CODE_PREFIXES):
        return None, None
    if re.match(r"^[A-Za-z_]\w*(?:\s+[\w@.-]+)*$", before):
        speaker = speaker_from_prefix(before)
        return "dialogue", speaker
    return None, None


def custom_call_units(
    rel: str,
    line_no: int,
    line: str,
    label: Optional[str],
    spans: List[Dict[str, Any]],
    rules: Dict[str, Any],
) -> List[Dict[str, Any]]:
    custom = rules.get("custom_call_text_args", {})
    if not custom:
        return []
    match = re.search(r"\b(?:call\s+)?([A-Za-z_]\w*)\s*\(", line)
    if not match:
        return []
    name = match.group(1)
    if name not in custom:
        return []
    selected = set(int(x) for x in custom[name])
    call_spans = [span for span in spans if span["literal_start"] >= match.end()]
    units = []
    for arg_index, span in enumerate(call_spans):
        if arg_index in selected and not is_resource_like(span["text"], rules):
            units.append(unit_from_span(rel, line_no, line, span, "custom_call", None, label, helper=name))
    return units


def unit_from_span(
    rel: str,
    line_no: int,
    line: str,
    span: Dict[str, Any],
    kind: str,
    speaker: Optional[str],
    label: Optional[str],
    helper: Optional[str] = None,
) -> Dict[str, Any]:
    text = span["text"]
    return {
        "id": make_id(rel, line_no, span["content_start"], text),
        "file": rel,
        "line": line_no,
        "kind": kind,
        "speaker": speaker,
        "label": label,
        "helper": helper,
        "source": text,
        "translation": "",
        "constraints": {
            "preserve_tokens": sorted(placeholder_counter(text).elements()),
            "do_not_translate": "Ren'Py code, labels, variables, speaker keys, file paths, text tags, and bracket interpolation.",
        },
        "span": {
            "literal_start": span["literal_start"],
            "literal_end": span["literal_end"],
            "content_start": span["content_start"],
            "content_end": span["content_end"],
            "quote": span["quote"],
        },
        "source_line": line.rstrip("\n\r"),
    }


def export_units(root: Path, rules: Dict[str, Any]) -> List[Dict[str, Any]]:
    units: List[Dict[str, Any]] = []
    seen: set = set()
    for path in iter_rpy_files(root, rules):
        rel = path.relative_to(root).as_posix()
        lines = read_text(path).splitlines(keepends=True)
        label: Optional[str] = None
        menu_indents: List[int] = []
        for line_no, line in enumerate(lines, 1):
            stripped = line.strip()
            indent = line_indent(line)
            if stripped and not stripped.startswith("#"):
                while menu_indents and indent <= menu_indents[-1] and not stripped.startswith('"'):
                    menu_indents.pop()
            label_match = re.match(r"\s*label\s+([A-Za-z_]\w*)", line)
            if label_match:
                label = label_match.group(1)
            if re.match(r"\s*menu\s*(?:\([^)]+\))?\s*:", line):
                menu_indents.append(indent)
            if not stripped or stripped.startswith("#"):
                continue
            spans = find_string_spans(line)
            if not spans:
                continue

            custom_units = custom_call_units(rel, line_no, line, label, spans, rules)
            for unit in custom_units:
                units.append(unit)
                seen.add((line_no, unit["span"]["content_start"]))

            in_menu = bool(menu_indents)
            for span in spans:
                key = (line_no, span["content_start"])
                if key in seen:
                    continue
                kind, speaker = classify_statement(line, span, in_menu, rules)
                if not kind:
                    continue
                units.append(unit_from_span(rel, line_no, line, span, kind, speaker, label))
    return units


def scan_project(root: Path, rules: Dict[str, Any]) -> Dict[str, Any]:
    files = list(iter_rpy_files(root, rules))
    character_defs = []
    helper_candidates: Dict[str, Dict[str, Any]] = {}
    label_count = 0
    for path in files:
        rel = path.relative_to(root).as_posix()
        for line_no, line in enumerate(read_text(path).splitlines(), 1):
            if re.match(r"\s*label\s+([A-Za-z_]\w*)", line):
                label_count += 1
            char_match = re.match(
                r"\s*(?:define|default)\s+([A-Za-z_]\w*)\s*=\s*(?:DynamicCharacter|Character)\(",
                line,
            )
            if char_match:
                character_defs.append({"file": rel, "line": line_no, "key": char_match.group(1)})
            call_match = re.search(r"\b(?:call\s+)?([A-Za-z_]\w*)\s*\(", line)
            if call_match:
                spans = find_string_spans(line)
                if len(spans) >= 2:
                    name = call_match.group(1)
                    item = helper_candidates.setdefault(name, {"count": 0, "examples": []})
                    item["count"] += 1
                    if len(item["examples"]) < 3:
                        item["examples"].append({"file": rel, "line": line_no, "text_args": [s["text"] for s in spans]})
    return {
        "source_dir": str(root),
        "rpy_file_count": len(files),
        "label_count": label_count,
        "character_definitions": character_defs[:200],
        "helper_candidates": helper_candidates,
        "suggested_rules": rules,
    }


def write_jsonl(path: Path, rows: Iterable[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8-sig") as fh:
        for line_no, line in enumerate(fh, 1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise SystemExit(f"{path}:{line_no}: invalid JSONL: {exc}") from exc
    return rows


def get_translation(row: Dict[str, Any]) -> str:
    for key in TRANSLATION_KEYS:
        value = row.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return ""


def batch_units(input_jsonl: Path, output_dir: Path, max_source_chars: int) -> List[Path]:
    rows = read_jsonl(input_jsonl)
    output_dir.mkdir(parents=True, exist_ok=True)
    batches: List[List[Dict[str, Any]]] = []
    current: List[Dict[str, Any]] = []
    current_chars = 0
    for row in rows:
        size = len(row.get("source", ""))
        if current and current_chars + size > max_source_chars:
            batches.append(current)
            current = []
            current_chars = 0
        current.append(row)
        current_chars += size
    if current:
        batches.append(current)
    paths = []
    for index, batch in enumerate(batches, 1):
        out = output_dir / f"batch_{index:04d}.jsonl"
        write_jsonl(out, batch)
        paths.append(out)
    return paths


def audit_rows(rows: List[Dict[str, Any]], allow_missing: bool) -> Tuple[int, int]:
    errors = 0
    warnings = 0
    ids = collections.Counter(row.get("id") for row in rows)
    for unit_id, count in ids.items():
        if unit_id and count > 1:
            print(f"ERROR duplicate id: {unit_id}", file=sys.stderr)
            errors += 1
    for row in rows:
        unit_id = row.get("id", "<missing-id>")
        source = str(row.get("source", ""))
        translation = get_translation(row)
        if not translation:
            message = f"missing translation: {unit_id}"
            if allow_missing:
                print(f"WARNING {message}", file=sys.stderr)
                warnings += 1
            else:
                print(f"ERROR {message}", file=sys.stderr)
                errors += 1
            continue
        if "\n" in translation or "\r" in translation:
            print(f"ERROR translation contains raw newline: {unit_id}", file=sys.stderr)
            errors += 1
        source_tokens = placeholder_counter(source)
        target_tokens = placeholder_counter(translation)
        if source_tokens != target_tokens:
            print(
                f"ERROR token mismatch: {unit_id}: source={dict(source_tokens)} target={dict(target_tokens)}",
                file=sys.stderr,
            )
            errors += 1
    return errors, warnings


def encode_string_content(text: str, quote: str) -> str:
    text = text.replace("\\", "\\\\")
    text = text.replace("\r\n", "\\n").replace("\n", "\\n").replace("\r", "\\n")
    text = text.replace("\t", "\\t")
    text = text.replace(quote, "\\" + quote)
    return text


def apply_translations(source_dir: Path, translations_jsonl: Path, output_dir: Path) -> Dict[str, Any]:
    if source_dir.resolve() == output_dir.resolve():
        raise SystemExit("Refusing to apply translations in-place. Use a separate --output-dir.")

    rows = [row for row in read_jsonl(translations_jsonl) if get_translation(row)]
    grouped: Dict[str, List[Dict[str, Any]]] = collections.defaultdict(list)
    for row in rows:
        grouped[row["file"]].append(row)

    changed_files = []
    skipped = []
    for rel, file_rows in sorted(grouped.items()):
        source_file = source_dir / rel
        if not source_file.exists():
            skipped.append({"file": rel, "reason": "source file missing"})
            continue
        lines = read_text(source_file).splitlines(keepends=True)
        by_line: Dict[int, List[Dict[str, Any]]] = collections.defaultdict(list)
        for row in file_rows:
            by_line[int(row["line"])].append(row)
        for line_no, replacements in by_line.items():
            if line_no < 1 or line_no > len(lines):
                skipped.append({"file": rel, "line": line_no, "reason": "line out of range"})
                continue
            line = lines[line_no - 1]
            for row in sorted(replacements, key=lambda r: int(r["span"]["content_start"]), reverse=True):
                span = row["span"]
                start = int(span["content_start"])
                end = int(span["content_end"])
                quote = span.get("quote", '"')
                if start > len(line) or end > len(line) or start > end:
                    skipped.append({"id": row.get("id"), "reason": "span out of range"})
                    continue
                current_raw = line[int(span["literal_start"]) : int(span["literal_end"])]
                current_text = decode_literal(current_raw)
                if current_text != row.get("source"):
                    skipped.append({"id": row.get("id"), "reason": "source text mismatch"})
                    continue
                encoded = encode_string_content(get_translation(row), quote)
                line = line[:start] + encoded + line[end:]
            lines[line_no - 1] = line
        target = output_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("".join(lines), encoding="utf-8", newline="")
        changed_files.append(rel)
    return {"changed_files": changed_files, "skipped": skipped}


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare Ren'Py .rpy story translation units.")
    sub = parser.add_subparsers(dest="command", required=True)

    scan = sub.add_parser("scan", help="Inspect .rpy files and suggest translation rules.")
    scan.add_argument("--source-dir", required=True, type=Path)
    scan.add_argument("--output", required=True, type=Path)
    scan.add_argument("--rules", type=Path)

    export = sub.add_parser("export", help="Export player-visible story strings as JSONL units.")
    export.add_argument("--source-dir", required=True, type=Path)
    export.add_argument("--output-jsonl", required=True, type=Path)
    export.add_argument("--rules", type=Path)

    batch = sub.add_parser("batch", help="Split translation units into smaller JSONL batches.")
    batch.add_argument("--input-jsonl", required=True, type=Path)
    batch.add_argument("--output-dir", required=True, type=Path)
    batch.add_argument("--max-source-chars", type=int, default=12000)

    audit = sub.add_parser("audit", help="Audit translated JSONL for placeholder and tag safety.")
    audit.add_argument("--translations-jsonl", required=True, type=Path)
    audit.add_argument("--allow-missing", action="store_true")

    apply_cmd = sub.add_parser("apply", help="Apply translated strings into .rpy overlay files.")
    apply_cmd.add_argument("--source-dir", required=True, type=Path)
    apply_cmd.add_argument("--translations-jsonl", required=True, type=Path)
    apply_cmd.add_argument("--output-dir", required=True, type=Path)

    args = parser.parse_args()

    if args.command == "scan":
        rules = load_rules(args.rules)
        result = scan_project(args.source_dir.resolve(), rules)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote scan report: {args.output}")
        return 0
    if args.command == "export":
        rules = load_rules(args.rules)
        units = export_units(args.source_dir.resolve(), rules)
        write_jsonl(args.output_jsonl, units)
        print(f"Exported {len(units)} translation units: {args.output_jsonl}")
        return 0
    if args.command == "batch":
        paths = batch_units(args.input_jsonl, args.output_dir, args.max_source_chars)
        print(f"Wrote {len(paths)} batch files to {args.output_dir}")
        return 0
    if args.command == "audit":
        rows = read_jsonl(args.translations_jsonl)
        errors, warnings = audit_rows(rows, args.allow_missing)
        print(f"Audit complete: errors={errors} warnings={warnings}")
        return 1 if errors else 0
    if args.command == "apply":
        result = apply_translations(args.source_dir.resolve(), args.translations_jsonl, args.output_dir.resolve())
        args.output_dir.mkdir(parents=True, exist_ok=True)
        manifest = args.output_dir / "translation_apply_manifest.json"
        manifest.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if result["skipped"]:
            print(f"Applied with skipped entries. See {manifest}", file=sys.stderr)
            return 1
        print(f"Applied translations to {len(result['changed_files'])} files. See {manifest}")
        return 0
    raise AssertionError(args.command)


if __name__ == "__main__":
    raise SystemExit(main())
