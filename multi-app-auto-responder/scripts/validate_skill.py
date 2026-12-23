#!/usr/bin/env python3
"""Validate an Agensi.io skill directory and optional ZIP archive."""

from __future__ import annotations

import argparse
import json
import os
import re
import stat
import sys
import zipfile
from pathlib import Path

MAX_NAME_LEN = 64
MAX_DESC_LEN = 1024
MAX_SCRIPT_BYTES = 20480
MAX_ZIP_BYTES = 52428800
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")

FORBIDDEN_EXTS = (".apk", ".jar", ".exe", ".dll", ".so", ".class", ".pyc", ".pyo", ".ds_store")
FORBIDDEN_NAMES = {"node_modules", "site-packages", "__pycache__", "venv", ".venv", "__macosx", ".git", ".ds_store"}
REQUIRED_DIRS = ("references", "assets", "scripts")

SECRET_PATTERNS = [
    ("Google/Gemini API key", re.compile(r"AIza[0-9A-Za-z_-]{35}")),
    ("Generic sk- token", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("GitHub classic PAT", re.compile(r"\bghp_[A-Za-z0-9]{36}\b")),
    ("GitHub fine-grained PAT", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("AWS access key ID", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("Private key PEM block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
]


def _unquote(val: str) -> str:
    val = val.strip()
    if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
        return val[1:-1]
    return val


def parse_frontmatter(text: str) -> tuple[dict[str, object] | None, list[str]]:
    """Parse minimal YAML frontmatter from SKILL.md using stdlib only."""
    errors: list[str] = []
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, ["SKILL.md must start with '---' YAML frontmatter delimiter."]

    end_idx = next((idx for idx in range(1, len(lines)) if lines[idx].strip() == "---"), None)
    if end_idx is None:
        return None, ["SKILL.md frontmatter is missing closing '---' delimiter."]

    fm_lines = lines[1:end_idx]
    data: dict[str, object] = {}
    i = 0
    while i < len(fm_lines):
        raw = fm_lines[i]
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        if raw.startswith((" ", "\t")) or ":" not in raw:
            errors.append(f"Invalid frontmatter line {i + 2}: {raw!r}")
            i += 1
            continue

        key, rest = raw.split(":", 1)
        key, rest_s = key.strip(), rest.strip()
        if rest_s in (">", "|", ">-", "|-"):
            block: list[str] = []
            i += 1
            while i < len(fm_lines) and (fm_lines[i].startswith((" ", "\t")) or not fm_lines[i].strip()):
                if fm_lines[i].strip():
                    block.append(fm_lines[i].strip())
                i += 1
            data[key] = ("\n" if rest_s.startswith("|") else " ").join(block)
        elif rest_s == "":
            nested: dict[str, str] = {}
            i += 1
            while i < len(fm_lines):
                nxt = fm_lines[i]
                if not nxt.strip() or nxt.strip().startswith("#"):
                    i += 1
                    continue
                if nxt.startswith((" ", "\t")):
                    if ":" in nxt.strip():
                        sk, sv = nxt.strip().split(":", 1)
                        nested[sk.strip()] = _unquote(sv)
                    i += 1
                else:
                    break
            data[key] = nested if nested else ""
        else:
            data[key] = _unquote(rest_s)
            i += 1
    return data, errors


def scan_text_for_secrets(text: str, source_label: str) -> list[str]:
    return [f"Potential {lbl} detected in {source_label}" for lbl, pat in SECRET_PATTERNS if pat.search(text)]


def check_forbidden_parts(parts: tuple[str, ...], display_path: str) -> list[str]:
    errors = [f"Forbidden entry/directory '{p}' at {display_path}" for p in parts if p.lower() in FORBIDDEN_NAMES]
    last = parts[-1].lower() if parts else ""
    for ext in FORBIDDEN_EXTS:
        if last.endswith(ext):
            errors.append(f"Forbidden file extension '{ext}' at {display_path}")
            break
    return errors


def validate_skill_dir(skill_dir: Path) -> tuple[list[str], list[str], dict[str, object]]:
    errors: list[str] = []
    warnings: list[str] = []
    stats: dict[str, object] = {"skill_dir": str(skill_dir), "script_sizes": {}}

    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        errors.append("Missing required file: SKILL.md")
    else:
        try:
            content = skill_md.read_text(encoding="utf-8")
        except OSError as exc:
            errors.append(f"Unable to read SKILL.md: {exc}")
            content = ""
        if content:
            fm, fm_errors = parse_frontmatter(content)
            errors.extend(fm_errors)
            if fm is not None:
                name, desc = fm.get("name"), fm.get("description")
                if not isinstance(name, str) or not name:
                    errors.append("Frontmatter 'name' must be a non-empty string.")
                else:
                    stats["name"] = name
                    if len(name) > MAX_NAME_LEN:
                        errors.append(f"Frontmatter 'name' exceeds {MAX_NAME_LEN} chars ({len(name)}).")
                    if not NAME_RE.match(name):
                        errors.append(f"Frontmatter 'name' ({name!r}) must match ^[a-z0-9]+(-[a-z0-9]+)*$.")
                if not isinstance(desc, str) or not desc:
                    errors.append("Frontmatter 'description' must be a non-empty string.")
                else:
                    stats["description_length"] = len(desc)
                    if len(desc) > MAX_DESC_LEN:
                        errors.append(f"Frontmatter 'description' exceeds {MAX_DESC_LEN} chars ({len(desc)}).")
                for rec in ("license", "compatibility", "metadata"):
                    if not fm.get(rec):
                        warnings.append(f"Recommended frontmatter field '{rec}' is missing or empty.")

    for req_dir in REQUIRED_DIRS:
        if not (skill_dir / req_dir).is_dir():
            errors.append(f"Missing required directory: {req_dir}/")

    script_sizes: dict[str, int] = {}
    for root, dirs, files in os.walk(skill_dir):
        rel_root = Path(root).relative_to(skill_dir)
        for dname in dirs:
            dpath = Path(root) / dname
            rel_dir = rel_root / dname if rel_root != Path(".") else Path(dname)
            if dpath.is_symlink():
                errors.append(f"Forbidden symlink directory at {rel_dir}/")
            errors.extend(check_forbidden_parts(rel_dir.parts, f"{rel_dir}/"))
        for fname in files:
            fpath = Path(root) / fname
            rel_file = rel_root / fname if rel_root != Path(".") else Path(fname)
            rel_str = rel_file.as_posix()
            if fpath.is_symlink():
                errors.append(f"Forbidden symlink file at {rel_str}")
                continue
            errors.extend(check_forbidden_parts(rel_file.parts, rel_str))
            try:
                raw = fpath.read_bytes()
            except OSError as exc:
                errors.append(f"Unable to read {rel_str}: {exc}")
                continue
            if rel_file.parts and rel_file.parts[0] == "scripts":
                script_sizes[rel_str] = len(raw)
                if len(raw) >= MAX_SCRIPT_BYTES:
                    errors.append(f"Script '{rel_str}' is {len(raw)} bytes (must be < {MAX_SCRIPT_BYTES}).")
            if b"\x00" not in raw:
                errors.extend(scan_text_for_secrets(raw.decode("utf-8", errors="replace"), rel_str))

    stats["script_sizes"] = script_sizes
    return errors, warnings, stats


def validate_zip_archive(zip_path: Path) -> tuple[list[str], dict[str, object]]:
    errors: list[str] = []
    zip_size = zip_path.stat().st_size
    stats: dict[str, object] = {"zip_path": str(zip_path), "zip_size_bytes": zip_size}
    if zip_size >= MAX_ZIP_BYTES:
        errors.append(f"ZIP archive is {zip_size} bytes (must be < {MAX_ZIP_BYTES}).")

    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            infos = zf.infolist()
            stats["entry_count"] = len(infos)
            has_skill_md = False
            for info in infos:
                parts = tuple(p for p in Path(info.filename).parts if p not in ("", "."))
                if not parts:
                    continue
                errors.extend(check_forbidden_parts(parts, f"zip:{info.filename}"))
                if stat.S_ISLNK(info.external_attr >> 16):
                    errors.append(f"Forbidden symlink entry in zip:{info.filename}")
                if info.is_dir():
                    continue
                if parts[-1] == "SKILL.md" and len(parts) <= 2:
                    has_skill_md = True
                if "scripts" in parts[:-1] and info.file_size >= MAX_SCRIPT_BYTES:
                    errors.append(f"ZIP script '{info.filename}' is {info.file_size} bytes (must be < {MAX_SCRIPT_BYTES}).")
                raw = zf.read(info.filename)
                if b"\x00" not in raw:
                    errors.extend(scan_text_for_secrets(raw.decode("utf-8", errors="replace"), f"zip:{info.filename}"))
            if not has_skill_md:
                errors.append("ZIP archive does not contain SKILL.md.")
    except zipfile.BadZipFile as exc:
        errors.append(f"Invalid ZIP archive '{zip_path}': {exc}")
    return errors, stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate an Agensi.io skill package and optional ZIP.")
    parser.add_argument("skill_dir", help="Path to skill directory (containing SKILL.md).")
    parser.add_argument("--zip", dest="zip_path", help="Optional path to packaged .zip archive.")
    parser.add_argument("--expected-name", dest="expected_name", help="Optional required skill slug name.")
    parser.add_argument("--json", action="store_true", help="Emit JSON validation report.")
    args = parser.parse_args(argv)

    skill_dir = Path(args.skill_dir)
    if not skill_dir.is_dir():
        msg = f"Target skill directory does not exist or is not a directory: {skill_dir}"
        print(json.dumps({"ok": False, "exit_code": 2, "errors": [msg]}, indent=2) if args.json else f"ERROR: {msg}", file=sys.stdout if args.json else sys.stderr)
        return 2

    zip_stats: dict[str, object] | None = None
    zip_errors: list[str] = []
    if args.zip_path:
        zip_path = Path(args.zip_path)
        if not zip_path.is_file():
            msg = f"ZIP archive path does not exist or is not a file: {zip_path}"
            print(json.dumps({"ok": False, "exit_code": 2, "errors": [msg]}, indent=2) if args.json else f"ERROR: {msg}", file=sys.stdout if args.json else sys.stderr)
            return 2
        zip_errors, zip_stats = validate_zip_archive(zip_path)

    errors, warnings, stats = validate_skill_dir(skill_dir)
    if args.expected_name and stats.get("name") != args.expected_name:
        errors.append(f"Skill name '{stats.get('name')}' does not match expected '{args.expected_name}'.")
    all_errors = errors + zip_errors
    ok = not all_errors

    if args.json:
        payload: dict[str, object] = {"ok": ok, "exit_code": 0 if ok else 1, "stats": stats, "warnings": warnings, "errors": all_errors}
        if zip_stats is not None:
            payload["zip_stats"] = zip_stats
        print(json.dumps(payload, indent=2))
    else:
        print(f"Validating skill directory: {skill_dir}")
        if "name" in stats:
            print(f"  Skill name: {stats['name']}")
        if "description_length" in stats:
            print(f"  Description length: {stats['description_length']}/{MAX_DESC_LEN}")
        for sname, sz in sorted(dict(stats["script_sizes"]).items()):
            if sz < MAX_SCRIPT_BYTES:
                print(f"  Script {sname}: {sz} bytes (< {MAX_SCRIPT_BYTES})")
        if zip_stats is not None:
            print(f"  ZIP archive: {zip_stats['zip_path']} ({zip_stats['zip_size_bytes']} bytes)")
        for warn in warnings:
            print(f"  WARNING: {warn}")
        if ok:
            print("PASS: All Agensi.io packaging and zero-secret checks succeeded.")
        else:
            for err in all_errors:
                print(f"  FAIL: {err}", file=sys.stderr)
            print(f"FAIL: {len(all_errors)} validation error(s) found.", file=sys.stderr)

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
