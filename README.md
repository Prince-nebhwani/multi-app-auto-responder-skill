# `multi-app-auto-responder` — Agensi.io AI Agent Skill & Companion Setup

An [Agensi.io](https://agensi.io) AI agent skill package derived from [Prince-nebhwani/Multi-App-Auto-Responder](https://github.com/Prince-nebhwani/Multi-App-Auto-Responder) (`v1.0.0`). It packages context-aware WhatsApp reply drafting, customizable tone presets, prompt-injection defense, scheduled follow-up planning, optional cost-gated Agensi hosted tools, and a Linux/phone companion setup workflow for the open-source Android app.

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
│   │   └── phone-linux-setup.md             # Manual & Linux ADB setup for v1.0.0 APK
│   ├── assets/
│   │   └── reply-templates.md               # Copy-paste WhatsApp & security alert templates
│   └── scripts/
│       ├── validate_skill.py                # Zero-dependency skill & ZIP validator (< 20 KB)
│       └── setup_android_app.py             # Zero-dependency APK verifier & ADB installer (< 20 KB)
└── tests/                                   # Excluded from multi-app-auto-responder.zip
    ├── test_validate_skill.py
    ├── test_setup_android_app.py
    └── test_dry_runs.py
```

---

## Linux & Phone Companion Quickstart

Linux desktops do not have an official native WhatsApp Desktop client, forcing many users to juggle browser tabs or switch back to their phone. The companion **`Multi-App-Auto-Responder` (`v1.0.0`)** Android app runs directly on your phone using Android's standard `NotificationListenerService` + `RemoteInput` APIs (the same mechanism used by Wear OS and Android Auto) with zero WhatsApp ban risk.

### Pinned Official `v1.0.0` Release Metadata
- **Release URL:** `https://github.com/Prince-nebhwani/Multi-App-Auto-Responder/releases/tag/v1.0.0`
- **APK URL:** `https://github.com/Prince-nebhwani/Multi-App-Auto-Responder/releases/download/v1.0.0/Multi-App-Auto-Responder.apk`
- **Android Package ID:** `com.aistudio.whatsappautoresponder.zkympl`
- **Main Activity:** `com.example.MainActivity`
- **Exact Byte Size:** `19751318` bytes (`19,751,318` bytes)
- **Exact SHA-256:** `304930a35bc60196502c068fd0bca5a59a816ad60a80299abc05cc357b848fb3`

### Automated Setup from Linux (with USB Debugging)
Enable **Developer options -> USB debugging** on your Android phone, connect via USB, accept the RSA fingerprint prompt, and run:

```bash
# 1. Check Python 3, ADB, and connected Android device readiness (always exits 0)
python3 multi-app-auto-responder/scripts/setup_android_app.py --check

# 2. Preview planned download, SHA-256 check, and ADB commands without changing anything
python3 multi-app-auto-responder/scripts/setup_android_app.py --dry-run --auto-install

# 3. Download to system temp dir (never inside the skill folder) and verify SHA-256 + size only
python3 multi-app-auto-responder/scripts/setup_android_app.py --verify-only

# 4. Verify official APK and install onto your phone via ADB
python3 multi-app-auto-responder/scripts/setup_android_app.py --auto-install
```

*(If multiple phones/emulators are attached, pass `--serial <DEVICE_SERIAL>`. To verify a pre-downloaded APK offline, pass `--apk-path /path/to/Multi-App-Auto-Responder.apk`.)*

### Mandatory Post-Install Steps on the Phone
1. **Allow Restricted Settings (Android 13/14/15):** `Settings -> Apps -> Multi-App Auto-Responder -> ⋮ -> Allow restricted settings`.
2. **Grant Notification Access:** Open the app -> tap **Enable Notification Access** -> toggle **Multi-App Auto-Responder** ON.
3. **Disable Battery Optimization:** `Settings -> Apps -> Multi-App Auto-Responder -> Battery -> Unrestricted` (and enable OEM **Autostart** / **Recent Apps Lock** if applicable).
4. **Enter Your Own Gemini API Key (BYOK):** Create a free personal key at `https://aistudio.google.com/app/apikey` and paste it **inside the Android app UI only**.

For manual phone-only installation (including Obtainium), see [`multi-app-auto-responder/references/phone-linux-setup.md`](multi-app-auto-responder/references/phone-linux-setup.md).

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
