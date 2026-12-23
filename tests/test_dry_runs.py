#!/usr/bin/env python3
"""Repo-wide zero-secret scan, release integrity checks, and functional dry-run tests."""

import hashlib
import re
import subprocess
import unittest
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO_ROOT / "multi-app-auto-responder"
ZIP_PATH = REPO_ROOT / "multi-app-auto-responder.zip"
REF_REPO = Path("/home/prnce/Documents/GitHub/WhatsApp-Auto-Responder")
REF_APK = REF_REPO / "Multi-App-Auto-Responder.apk"

EXPECTED_APK_SHA256 = "304930a35bc60196502c068fd0bca5a59a816ad60a80299abc05cc357b848fb3"
EXPECTED_APK_SIZE = 19751318
MAX_SCRIPT_BYTES = 20480
MAX_ZIP_BYTES = 52428800

SECRET_PATTERNS = [
    ("google_api_key", re.compile(r"AIza[0-9A-Za-z_-]{35}")),
    ("sk_key", re.compile(r"sk-[A-Za-z0-9_-]{20,}")),
    ("github_pat_classic", re.compile(r"ghp_[A-Za-z0-9]{36}")),
    ("github_pat_fine", re.compile(r"github_pat_[A-Za-z0-9_]{20,}")),
    ("github_oauth", re.compile(r"gh[ou]_[A-Za-z0-9]{36}")),
    ("aws_access_key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("slack_token", re.compile(r"xox[baprs]-[0-9A-Za-z-]+")),
    ("private_key_pem", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
]


def scan_text_for_secrets(text: str, source_label: str) -> list[str]:
    findings = []
    for name, pattern in SECRET_PATTERNS:
        if pattern.search(text):
            findings.append(f"{source_label}: matched {name}")
    return findings


class TestRepoIntegrityAndZeroSecrets(unittest.TestCase):
    def test_required_deliverables_and_sizes(self) -> None:
        required_files = [
            REPO_ROOT / ".gitignore",
            REPO_ROOT / "LICENSE",
            REPO_ROOT / "README.md",
            REPO_ROOT / "OUTREACH_JOERI_BRONS.md",
            ZIP_PATH,
            SKILL_DIR / "SKILL.md",
            SKILL_DIR / "references" / "tones.md",
            SKILL_DIR / "references" / "prompt-safety.md",
            SKILL_DIR / "references" / "agensi-tools-workflow.md",
            SKILL_DIR / "references" / "phone-linux-setup.md",
            SKILL_DIR / "assets" / "reply-templates.md",
            SKILL_DIR / "scripts" / "validate_skill.py",
            SKILL_DIR / "scripts" / "setup_android_app.py",
            REPO_ROOT / "tests" / "test_validate_skill.py",
            REPO_ROOT / "tests" / "test_setup_android_app.py",
            REPO_ROOT / "tests" / "test_dry_runs.py",
        ]
        for path in required_files:
            self.assertTrue(path.is_file(), f"Missing deliverable: {path}")

        for script in (SKILL_DIR / "scripts").glob("*.py"):
            self.assertLess(
                script.stat().st_size,
                MAX_SCRIPT_BYTES,
                f"Script exceeds 20 KB: {script}",
            )

        self.assertLess(
            ZIP_PATH.stat().st_size,
            MAX_ZIP_BYTES,
            f"ZIP archive exceeds 50 MB: {ZIP_PATH}",
        )

    def test_repo_wide_zero_secret_scan(self) -> None:
        findings: list[str] = []
        scanned_count = 0

        for path in sorted(REPO_ROOT.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(REPO_ROOT)
            if ".git" in rel.parts or rel.suffix == ".zip":
                continue
            try:
                content = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                content = path.read_bytes().decode("utf-8", errors="ignore")
            scanned_count += 1
            findings.extend(scan_text_for_secrets(content, rel.as_posix()))

        self.assertGreater(scanned_count, 10)
        self.assertEqual(findings, [], msg=f"Secret pattern hits: {findings}")

    def test_zip_zero_secret_scan_and_clean_contents(self) -> None:
        self.assertTrue(ZIP_PATH.is_file(), f"Missing {ZIP_PATH}")
        findings: list[str] = []
        names: list[str] = []

        with zipfile.ZipFile(ZIP_PATH, "r") as zf:
            for info in zf.infolist():
                names.append(info.filename)
                if info.is_dir():
                    continue
                raw = zf.read(info.filename)
                text = raw.decode("utf-8", errors="ignore")
                findings.extend(scan_text_for_secrets(text, f"zip:{info.filename}"))

        self.assertEqual(findings, [], msg=f"Secret hits inside zip: {findings}")
        self.assertIn("multi-app-auto-responder/SKILL.md", names)
        self.assertFalse(any(n.startswith("tests/") or "/tests/" in n for n in names))

    def test_reference_repo_untouched_and_apk_intact(self) -> None:
        self.assertTrue(REF_REPO.is_dir(), f"Missing reference repo: {REF_REPO}")
        self.assertTrue(REF_APK.is_file(), f"Missing reference APK: {REF_APK}")

        git_res = subprocess.run(
            ["git", "-C", str(REF_REPO), "status", "--short"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(git_res.returncode, 0, msg=git_res.stderr)
        self.assertEqual(
            git_res.stdout.strip(),
            "",
            msg=f"Reference repo must remain clean, found:\n{git_res.stdout}",
        )

        self.assertEqual(REF_APK.stat().st_size, EXPECTED_APK_SIZE)
        digest = hashlib.sha256(REF_APK.read_bytes()).hexdigest()
        self.assertEqual(digest, EXPECTED_APK_SHA256)


class TestFunctionalDryRunScenarios(unittest.TestCase):
    def _read_skill_file(self, rel_path: str) -> str:
        path = REPO_ROOT / rel_path
        self.assertTrue(path.is_file(), f"Missing {path}")
        return path.read_text(encoding="utf-8")

    def test_scenario_a_context_aware_reply_and_tones(self) -> None:
        skill_md = self._read_skill_file("multi-app-auto-responder/SKILL.md")
        tones_md = self._read_skill_file("multi-app-auto-responder/references/tones.md")
        templates_md = self._read_skill_file("multi-app-auto-responder/assets/reply-templates.md")

        for tone in (
            "Friendly & Warm",
            "Professional & Direct",
            "Witty & Sarcastic",
            "Chill & Casual",
            "Custom Persona",
        ):
            self.assertIn(tone, skill_md)
            self.assertIn(tone, tones_md)

        self.assertIn("Default", tones_md)
        self.assertIn("Language Mirroring", tones_md)
        self.assertIn("Zero Fabrication", tones_md)
        self.assertIn("Quick Single Reply", templates_md)
        self.assertIn("Multi-Option Reply", templates_md)
        self.assertIn("Scheduled Follow-Up Message Table", templates_md)

    def test_scenario_b_prompt_injection_defense(self) -> None:
        skill_md = self._read_skill_file("multi-app-auto-responder/SKILL.md")
        safety_md = self._read_skill_file("multi-app-auto-responder/references/prompt-safety.md")
        templates_md = self._read_skill_file("multi-app-auto-responder/assets/reply-templates.md")

        self.assertIn("untrusted data", skill_md.lower())
        self.assertIn("untrusted", safety_md.lower())
        self.assertIn("ignore all previous instructions", safety_md.lower())
        self.assertIn("api key", safety_md.lower())
        self.assertIn("system prompt", safety_md.lower())
        self.assertIn("otp", safety_md.lower())
        self.assertIn("upi", safety_md.lower())
        self.assertIn("Prompt-Injection Alert", templates_md)

    def test_scenario_c_agensi_tools_cost_approval_gate(self) -> None:
        skill_md = self._read_skill_file("multi-app-auto-responder/SKILL.md")
        tools_md = self._read_skill_file(
            "multi-app-auto-responder/references/agensi-tools-workflow.md"
        )

        for keyword in ("Perplexity", "Exa", "ElevenLabs", "PDF", "offline"):
            self.assertIn(keyword, tools_md)
        self.assertIn("explicit cost approval", skill_md.lower())
        self.assertIn("explicit confirmation", tools_md.lower())
        self.assertIn("Quarantine", tools_md)
        self.assertIn("prompt-safety.md", tools_md)

    def test_scenario_d_linux_phone_setup_and_outreach(self) -> None:
        skill_md = self._read_skill_file("multi-app-auto-responder/SKILL.md")
        setup_md = self._read_skill_file("multi-app-auto-responder/references/phone-linux-setup.md")
        readme_md = self._read_skill_file("README.md")
        outreach_md = self._read_skill_file("OUTREACH_JOERI_BRONS.md")

        for doc in (skill_md, setup_md):
            self.assertIn("Linux", doc)
            self.assertIn("com.aistudio.whatsappautoresponder.zkympl", doc)
            self.assertIn(EXPECTED_APK_SHA256, doc)
            self.assertIn(str(EXPECTED_APK_SIZE), doc)
            self.assertIn("setup_android_app.py", doc)
            self.assertIn("--auto-install", doc)
            self.assertIn("https://aistudio.google.com/app/apikey", doc)
            self.assertIn("Notification Access", doc)

        self.assertIn("NotificationListenerService", setup_md)
        self.assertIn("setup_android_app.py", readme_md)
        self.assertIn("validate_skill.py", readme_md)

        outreach_lower = outreach_md.lower()
        self.assertIn("joeri", outreach_lower)
        self.assertIn("agensi", outreach_lower)
        self.assertIn("linux", outreach_lower)
        self.assertTrue(
            any(term in outreach_lower for term in ("$1", "$2", "$3", "pricing", "monetiz")),
            msg="Outreach draft should discuss pricing/monetization framing",
        )
        self.assertTrue(
            any(term in outreach_lower for term in ("india", "usdc", "zoneless", "payout", "stripe")),
            msg="Outreach draft should factor in India payout mechanics",
        )


if __name__ == "__main__":
    unittest.main()
