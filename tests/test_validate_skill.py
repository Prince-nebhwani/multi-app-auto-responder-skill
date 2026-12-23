#!/usr/bin/env python3
"""Black-box acceptance and regression tests for scripts/validate_skill.py."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO_ROOT / "multi-app-auto-responder"
VALIDATE_SCRIPT = SKILL_DIR / "scripts" / "validate_skill.py"
ZIP_PATH = REPO_ROOT / "multi-app-auto-responder.zip"

MAX_SCRIPT_BYTES = 20480
MAX_ZIP_BYTES = 52428800


def make_frontmatter(
    name: str = "demo-skill",
    description: str = "A valid test skill description.",
    extra: str = "",
) -> str:
    lines = ["---"]
    if name is not None:
        lines.append(f"name: {name}")
    if description is not None:
        lines.append(f"description: {description}")
    lines.append("license: MIT")
    if extra:
        lines.append(extra.rstrip("\n"))
    lines.extend(["---", "", "# Demo Skill", "", "Body instructions."])
    return "\n".join(lines) + "\n"


def create_valid_skill_dir(base_dir: Path, dir_name: str = "demo-skill") -> Path:
    skill_dir = base_dir / dir_name
    (skill_dir / "references").mkdir(parents=True, exist_ok=True)
    (skill_dir / "assets").mkdir(parents=True, exist_ok=True)
    (skill_dir / "scripts").mkdir(parents=True, exist_ok=True)

    (skill_dir / "SKILL.md").write_text(make_frontmatter(name=dir_name), encoding="utf-8")
    (skill_dir / "references" / "guide.md").write_text("# Guide\nSafe content.\n", encoding="utf-8")
    (skill_dir / "assets" / "templates.md").write_text("# Templates\nHello.\n", encoding="utf-8")
    (skill_dir / "scripts" / "helper.py").write_text(
        "#!/usr/bin/env python3\nprint('ok')\n", encoding="utf-8"
    )
    return skill_dir


def create_zip_from_dir(source_dir: Path, zip_path: Path) -> Path:
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(source_dir.rglob("*")):
            if path.is_file():
                arcname = Path(source_dir.name) / path.relative_to(source_dir)
                zf.write(path, arcname.as_posix())
    return zip_path


def run_validator(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(VALIDATE_SCRIPT), *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
    )


class TestValidateSkill(unittest.TestCase):
    def test_real_package_passes(self) -> None:
        self.assertTrue(VALIDATE_SCRIPT.is_file(), f"Missing {VALIDATE_SCRIPT}")
        self.assertLess(VALIDATE_SCRIPT.stat().st_size, MAX_SCRIPT_BYTES)

        res = run_validator(str(SKILL_DIR))
        self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)

        res_json = run_validator(str(SKILL_DIR), "--json")
        self.assertEqual(res_json.returncode, 0, msg=res_json.stdout + res_json.stderr)
        payload = json.loads(res_json.stdout)
        self.assertIsInstance(payload, dict)

        if ZIP_PATH.is_file():
            res_zip = run_validator(str(SKILL_DIR), "--zip", str(ZIP_PATH), "--json")
            self.assertEqual(res_zip.returncode, 0, msg=res_zip.stdout + res_zip.stderr)
            zip_payload = json.loads(res_zip.stdout)
            self.assertIsInstance(zip_payload, dict)

    def test_invalid_cli_args_exit_2(self) -> None:
        res_empty = run_validator()
        self.assertEqual(res_empty.returncode, 2, msg=res_empty.stdout + res_empty.stderr)

        res_unknown = run_validator(str(SKILL_DIR), "--unknown-option")
        self.assertEqual(res_unknown.returncode, 2, msg=res_unknown.stdout + res_unknown.stderr)

        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "does-not-exist"
            res_missing = run_validator(str(missing))
            self.assertEqual(res_missing.returncode, 2, msg=res_missing.stdout + res_missing.stderr)

    def test_missing_skill_md_or_frontmatter_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill_dir = create_valid_skill_dir(Path(tmp))
            (skill_dir / "SKILL.md").unlink()
            res = run_validator(str(skill_dir))
            self.assertEqual(res.returncode, 1, msg=res.stdout + res.stderr)

        with tempfile.TemporaryDirectory() as tmp:
            skill_dir = create_valid_skill_dir(Path(tmp))
            (skill_dir / "SKILL.md").write_text("# No Frontmatter\nHello\n", encoding="utf-8")
            res = run_validator(str(skill_dir))
            self.assertEqual(res.returncode, 1, msg=res.stdout + res.stderr)

    def test_name_validation_cases(self) -> None:
        invalid_names = [
            "UpperCase",
            "has spaces",
            "under_score",
            "-leading-hyphen",
            "trailing-hyphen-",
            "double--hyphen",
            "a" * 65,
            "",
        ]
        for bad_name in invalid_names:
            with self.subTest(name=bad_name):
                with tempfile.TemporaryDirectory() as tmp:
                    skill_dir = create_valid_skill_dir(Path(tmp))
                    (skill_dir / "SKILL.md").write_text(
                        make_frontmatter(name=bad_name), encoding="utf-8"
                    )
                    res = run_validator(str(skill_dir))
                    self.assertEqual(res.returncode, 1, msg=res.stdout + res.stderr)

        with tempfile.TemporaryDirectory() as tmp:
            skill_dir = create_valid_skill_dir(Path(tmp))
            (skill_dir / "SKILL.md").write_text(
                make_frontmatter(name="a" * 64), encoding="utf-8"
            )
            res = run_validator(str(skill_dir))
            self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)

    def test_description_length_validation(self) -> None:
        for bad_desc in ("", "x" * 1025):
            with self.subTest(desc_len=len(bad_desc)):
                with tempfile.TemporaryDirectory() as tmp:
                    skill_dir = create_valid_skill_dir(Path(tmp))
                    (skill_dir / "SKILL.md").write_text(
                        make_frontmatter(description=bad_desc), encoding="utf-8"
                    )
                    res = run_validator(str(skill_dir))
                    self.assertEqual(res.returncode, 1, msg=res.stdout + res.stderr)

        with tempfile.TemporaryDirectory() as tmp:
            skill_dir = create_valid_skill_dir(Path(tmp))
            (skill_dir / "SKILL.md").write_text(
                make_frontmatter(description="x" * 1024), encoding="utf-8"
            )
            res = run_validator(str(skill_dir))
            self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)

    def test_script_size_limit_boundary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skill_dir = create_valid_skill_dir(Path(tmp))
            (skill_dir / "scripts" / "exact_limit.py").write_bytes(b"#" * MAX_SCRIPT_BYTES)
            res_fail = run_validator(str(skill_dir))
            self.assertEqual(res_fail.returncode, 1, msg=res_fail.stdout + res_fail.stderr)
            combined = res_fail.stdout + res_fail.stderr
            for line in combined.splitlines():
                if "exact_limit.py" in line:
                    self.assertNotIn("(< 20480)", line, msg=combined)

        with tempfile.TemporaryDirectory() as tmp:
            skill_dir = create_valid_skill_dir(Path(tmp))
            (skill_dir / "scripts" / "under_limit.py").write_bytes(b"#" * (MAX_SCRIPT_BYTES - 1))
            res_pass = run_validator(str(skill_dir))
            self.assertEqual(res_pass.returncode, 0, msg=res_pass.stdout + res_pass.stderr)

    def test_forbidden_extensions_rejected(self) -> None:
        forbidden_names = [
            "app.apk",
            "lib.jar",
            "tool.exe",
            "mod.dll",
            "native.so",
            "Main.class",
            "cache.pyc",
            "opt.pyo",
            ".DS_Store",
        ]
        for fname in forbidden_names:
            with self.subTest(filename=fname):
                with tempfile.TemporaryDirectory() as tmp:
                    skill_dir = create_valid_skill_dir(Path(tmp))
                    (skill_dir / "assets" / fname).write_bytes(b"binary")
                    res = run_validator(str(skill_dir))
                    self.assertEqual(res.returncode, 1, msg=res.stdout + res.stderr)

    def test_forbidden_directories_rejected(self) -> None:
        forbidden_dirs = [
            "node_modules",
            "__pycache__",
            ".venv",
            "venv",
            "site-packages",
            "__MACOSX",
            ".git",
        ]
        for dname in forbidden_dirs:
            with self.subTest(dirname=dname):
                with tempfile.TemporaryDirectory() as tmp:
                    skill_dir = create_valid_skill_dir(Path(tmp))
                    bad_dir = skill_dir / dname
                    bad_dir.mkdir(parents=True, exist_ok=True)
                    (bad_dir / "placeholder.txt").write_text("x", encoding="utf-8")
                    res = run_validator(str(skill_dir))
                    self.assertEqual(res.returncode, 1, msg=res.stdout + res.stderr)

    def test_secret_patterns_rejected_in_package(self) -> None:
        def synth(prefix: str, ch: str, count: int) -> str:
            return "".join([prefix, ch * count])

        synthetic_secrets = [
            ("gemini", synth("AIza", "0", 35)),
            ("sk", synth("sk-", "A", 24)),
            ("ghp", synth("ghp_", "B", 36)),
            ("github_pat", synth("github_pat_", "C", 24)),
            ("aws", synth("AKIA", "0", 16)),
            ("slack", "-".join(["xoxb", "123456", "789012", "abcdef"])),
            ("pem", " ".join(["-----BEGIN", "RSA PRIVATE KEY-----"])),
        ]
        for label, token in synthetic_secrets:
            with self.subTest(secret=label):
                with tempfile.TemporaryDirectory() as tmp:
                    skill_dir = create_valid_skill_dir(Path(tmp))
                    (skill_dir / "references" / "leak.md").write_text(
                        f"token={token}\n", encoding="utf-8"
                    )
                    res = run_validator(str(skill_dir))
                    self.assertEqual(res.returncode, 1, msg=res.stdout + res.stderr)

    def test_zip_validation_success_and_failures(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            skill_dir = create_valid_skill_dir(tmp_path)
            valid_zip = create_zip_from_dir(skill_dir, tmp_path / "valid.zip")
            res_ok = run_validator(str(skill_dir), "--zip", str(valid_zip))
            self.assertEqual(res_ok.returncode, 0, msg=res_ok.stdout + res_ok.stderr)

            # Secret inside zip only (directory on disk stays clean)
            secret_zip = tmp_path / "secret.zip"
            with zipfile.ZipFile(secret_zip, "w") as zf:
                zf.write(skill_dir / "SKILL.md", "demo-skill/SKILL.md")
                zf.writestr(
                    "demo-skill/references/leak.txt",
                    "key=" + "".join(["AIza", "9" * 35]),
                )
            res_secret = run_validator(str(skill_dir), "--zip", str(secret_zip))
            self.assertEqual(res_secret.returncode, 1, msg=res_secret.stdout + res_secret.stderr)

            # Forbidden extension inside zip
            apk_zip = tmp_path / "bad_ext.zip"
            with zipfile.ZipFile(apk_zip, "w") as zf:
                zf.write(skill_dir / "SKILL.md", "demo-skill/SKILL.md")
                zf.writestr("demo-skill/assets/app.apk", b"PK\x03\x04")
            res_ext = run_validator(str(skill_dir), "--zip", str(apk_zip))
            self.assertEqual(res_ext.returncode, 1, msg=res_ext.stdout + res_ext.stderr)

            # Forbidden directory inside zip
            macos_zip = tmp_path / "bad_dir.zip"
            with zipfile.ZipFile(macos_zip, "w") as zf:
                zf.write(skill_dir / "SKILL.md", "demo-skill/SKILL.md")
                zf.writestr("__MACOSX/._SKILL.md", b"meta")
            res_dir = run_validator(str(skill_dir), "--zip", str(macos_zip))
            self.assertEqual(res_dir.returncode, 1, msg=res_dir.stdout + res_dir.stderr)

            # Missing SKILL.md inside zip
            no_skill_zip = tmp_path / "no_skill.zip"
            with zipfile.ZipFile(no_skill_zip, "w") as zf:
                zf.writestr("demo-skill/README.md", "hi")
            res_no_skill = run_validator(str(skill_dir), "--zip", str(no_skill_zip))
            self.assertEqual(
                res_no_skill.returncode, 1, msg=res_no_skill.stdout + res_no_skill.stderr
            )

            # Oversized script inside zip
            big_script_zip = tmp_path / "big_script.zip"
            with zipfile.ZipFile(big_script_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.write(skill_dir / "SKILL.md", "demo-skill/SKILL.md")
                zf.writestr("demo-skill/scripts/huge.py", b"x" * MAX_SCRIPT_BYTES)
            res_big_script = run_validator(str(skill_dir), "--zip", str(big_script_zip))
            self.assertEqual(
                res_big_script.returncode, 1, msg=res_big_script.stdout + res_big_script.stderr
            )

            # Missing zip path
            res_missing_zip = run_validator(str(skill_dir), "--zip", str(tmp_path / "missing.zip"))
            self.assertIn(res_missing_zip.returncode, (1, 2))

            # Oversized zip (>= 50 MB)
            oversized_zip = tmp_path / "oversized.zip"
            with zipfile.ZipFile(oversized_zip, "w", compression=zipfile.ZIP_STORED) as zf:
                zf.write(skill_dir / "SKILL.md", "demo-skill/SKILL.md")
                zf.writestr("demo-skill/assets/blob.txt", b"0" * MAX_ZIP_BYTES)
            self.assertGreaterEqual(oversized_zip.stat().st_size, MAX_ZIP_BYTES)
            res_oversized = run_validator(str(skill_dir), "--zip", str(oversized_zip))
            self.assertEqual(
                res_oversized.returncode, 1, msg=res_oversized.stdout + res_oversized.stderr
            )


if __name__ == "__main__":
    unittest.main()
