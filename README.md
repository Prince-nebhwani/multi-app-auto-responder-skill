# `multi-app-auto-responder` — Agensi.io AI Agent Skill & Companion Setup

An [Agensi.io](https://agensi.io) AI agent skill package for context-aware multi-app chat reply drafting (WhatsApp, Telegram, Signal, Messenger, Instagram, Discord, Slack, SMS), customizable tone presets, prompt-injection defense, scheduled follow-up planning, and optional cost-gated Agensi hosted tools. Includes optional reading on the companion Android app ([Prince-nebhwani/Multi-App-Auto-Responder](https://github.com/Prince-nebhwani/Multi-App-Auto-Responder)) with an explicit user-agreement gate and zero bundled download/install scripts.

> **Upstream Release Preserved:** This standalone repository holds only the Agensi.io skill package, verification scripts, tests, and documentation. The official [`Multi-App-Auto-Responder` `v1.0.0` release](https://github.com/Prince-nebhwani/Multi-App-Auto-Responder/releases/tag/v1.0.0) and its signed `Multi-App-Auto-Responder.apk` remain completely untouched on GitHub.

---

## Repository Layout

```text
multi-app-auto-responder-skill/
├── .gitignore
├── LICENSE
├── README.md
├── OUTREACH_JOERI_BRONS.md
├── multi-app-auto-responder.zip              # Clean Agensi.io upload archive
├── multi-app-auto-responder/                 # Pure skill package (contents of .zip)
│   ├── SKILL.md                             # YAML frontmatter + 6-step agent workflow
│   ├── references/
│   │   ├── tones.md                         # 4 built-in personas + Custom Persona template
│   │   ├── prompt-safety.md                 # Anti-injection & high-risk topic rules
│   │   ├── agensi-tools-workflow.md         # Cost-approval gate for Perplexity/Exa/Fetch/STT
│   │   └── phone-linux-setup.md             # Optional reading on the Android companion app (no download links)
│   ├── assets/
│   │   └── reply-templates.md               # Copy-paste chat & security alert templates
│   └── scripts/
│       └── validate_skill.py                # Zero-dependency skill & ZIP validator (< 20 KB)
└── tests/                                   # Excluded from multi-app-auto-responder.zip
    ├── test_validate_skill.py
    └── test_dry_runs.py
```

---

## Companion App Note (Agensi.io Policy Compliant)

This skill works **100% standalone on desktop/CLI** for drafting, triaging, summarizing, and scheduling chat replies—and never downloads or installs external apps or scripts.

If a user specifically asks about unattended background auto-replies on Android, `SKILL.md` requires the agent to first explain that **once turned on for an enabled app, the companion app replies automatically with no per-message confirmation**, and obtain the user's **explicit agreement** before suggesting auto-reply workflows or referencing the **Multi-App Auto-Responder** Android app as optional reading.

---

## Agensi.io Packaging & Validation

Build a clean marketplace archive (excluding OS metadata and Python caches) and validate both the directory and the `.zip` using the stdlib-only validator:

```bash
rm -f multi-app-auto-responder.zip
zip -r multi-app-auto-responder.zip multi-app-auto-responder -x "*.DS_Store" "*__MACOSX*" "*__pycache__*" "*.pyc"

python3 multi-app-auto-responder/scripts/validate_skill.py multi-app-auto-responder --zip multi-app-auto-responder.zip
```

`validate_skill.py` enforces Agensi.io packaging constraints:
- Valid `SKILL.md` YAML frontmatter (`name` matching `^[a-z0-9]+(-[a-z0-9]+)*$` and `<= 64` chars; `description <= 1024` chars)
- Required directories (`references/`, `assets/`, `scripts/`)
- Every script in `scripts/` strictly `< 20480` bytes (`20 KB`)
- `multi-app-auto-responder.zip` strictly `< 52428800` bytes (`50 MB`)
- Zero forbidden binaries (`.apk`, `.jar`, `.exe`, `.dll`, `.so`, `.class`, `.pyc`, `.pyo`), dependency folders (`node_modules`, `site-packages`, `venv`, `.venv`, `__pycache__`), or `.DS_Store`/`__MACOSX` metadata
- Zero-secret scan across all skill files and archive entries

---

## Security Model

- **Zero Author Keys:** Zero API keys, tokens, secrets, or wallet addresses appear anywhere in the skill package, helper scripts, docs, or `.zip` archive.
- **User BYOK for Android:** `setup_android_app.py` never accepts `--api-key` and never reads Gemini API key environment variables; users enter their own key directly in the Android app.
- **Cost-Gated Agensi Hosted Tools:** Perplexity/Exa search, Page/PDF fetch, and ElevenLabs STT are strictly optional and **never** called without explicit user cost approval; zero-cost offline drafting is always available.
- **Prompt-Injection Defense:** Incoming messages, sender names, fetched pages/PDFs, and voice-note transcripts are quarantined as untrusted data; override commands and high-risk OTP/payment requests are flagged for human review.
- **Cryptographic APK Pinning:** `setup_android_app.py` enforces both exact byte size (`19751318`) and SHA-256 (`304930a35bc60196502c068fd0bca5a59a816ad60a80299abc05cc357b848fb3`), aborting and deleting untrusted downloads on mismatch.

---

## Outreach & Upstream Links

- **Agensi.io Outreach Draft:** [`OUTREACH_JOERI_BRONS.md`](OUTREACH_JOERI_BRONS.md)
- **Upstream Android App (`v1.0.0`):** [https://github.com/Prince-nebhwani/Multi-App-Auto-Responder](https://github.com/Prince-nebhwani/Multi-App-Auto-Responder)
- **License:** [MIT](LICENSE)
