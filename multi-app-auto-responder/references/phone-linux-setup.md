# Phone & Linux Companion Setup Guide (`Multi-App-Auto-Responder`)

When a user wants automatic replies running directly on their Android phone—especially **Linux users** who lack an official native WhatsApp Desktop client—guide them to set up the free, open-source **`Multi-App-Auto-Responder`** Android app (`v1.0.0`).

---

## 1. Why This Helps Linux & Mobile Users

- **No official Linux WhatsApp Desktop client:** Linux users often rely on browser tabs or frequent phone switching. Running the companion app on Android handles incoming WhatsApp and WhatsApp Business replies natively while away from the keyboard.
- **Zero WhatsApp ban risk:** Unlike web scrapers or modified APKs, the app does **not** touch WhatsApp servers or reverse-engineer WhatsApp protocols. It uses Android's official `NotificationListenerService` + `RemoteInput` notification reply action—the exact mechanism used by Wear OS watches and Android Auto.
- **Privacy-first & local:** Zero developer middleman servers. Reply logs and custom tones are stored locally in an on-device Android Room SQLite database, and `android:allowBackup="false"` prevents unauthorized ADB backup extraction.

---

## 2. Official `v1.0.0` Release Metadata & Checksums

- **GitHub Repository:** `https://github.com/Prince-nebhwani/Multi-App-Auto-Responder`
- **Landing Page:** `https://prince-nebhwani.github.io/Multi-App-Auto-Responder/`
- **Direct APK Download (`v1.0.0`):** `https://github.com/Prince-nebhwani/Multi-App-Auto-Responder/releases/download/v1.0.0/Multi-App-Auto-Responder.apk`
- **Obtainium Auto-Updates:** `obtainium://app/https%3A%2F%2Fgithub.com%2FPrince-nebhwani%2FMulti-App-Auto-Responder`
- **Android Package ID:** `com.aistudio.whatsappautoresponder.zkympl`
- **Main Activity:** `com.example.MainActivity`
- **Exact File Size:** `19751318` bytes (`19,751,318` bytes / ~18.84 MiB)
- **Exact SHA-256:** `304930a35bc60196502c068fd0bca5a59a816ad60a80299abc05cc357b848fb3`

> **Mandatory Verification Rule:** Always verify both exact byte size (`19751318`) and SHA-256 (`304930a35bc60196502c068fd0bca5a59a816ad60a80299abc05cc357b848fb3`) before installing the APK.

---

## 3. Option A — Linux / Desktop Automated Setup via `scripts/setup_android_app.py`

On Linux (or macOS/Windows with Python 3 and Android Platform Tools `adb`), use the bundled stdlib-only helper script `scripts/setup_android_app.py`.

### Prerequisites on the Android Phone
1. Open **Settings -> About phone** and tap **Build number** 7 times to enable **Developer options**.
2. Open **Settings -> System -> Developer options** and toggle **USB debugging** ON.
3. Connect the phone to your Linux PC via USB cable and accept the **"Allow USB debugging?"** RSA prompt on the phone screen.

### Helper Script Commands

1. **Check environment & ADB device readiness (non-destructive, exits `0`):**
   ```bash
   python3 scripts/setup_android_app.py --check
   ```
2. **Preview planned actions without downloading or modifying anything:**
   ```bash
   python3 scripts/setup_android_app.py --dry-run --auto-install
   ```
3. **Download to temp directory & verify official SHA-256 + byte size only:**
   ```bash
   python3 scripts/setup_android_app.py --verify-only
   ```
   *(Or verify an already-downloaded local APK offline:)*
   ```bash
   python3 scripts/setup_android_app.py --verify-only --apk-path /tmp/Multi-App-Auto-Responder.apk
   ```
4. **Verify official APK and install via ADB automatically:**
   ```bash
   python3 scripts/setup_android_app.py --auto-install
   ```
   *(If multiple Android devices are connected, pass `--serial <DEVICE_SERIAL>`.)*

> **Note on Updating:** If `adb install -r` reports `INSTALL_FAILED_UPDATE_INCOMPATIBLE`, an earlier unsigned or differently signed test build is installed—uninstall it first (`adb uninstall com.aistudio.whatsappautoresponder.zkympl`) and re-run `--auto-install`.

---

## 4. Option B — Manual Phone Setup (No USB / No PC)

1. On your Android phone, download `Multi-App-Auto-Responder.apk` (`v1.0.0`) from the official GitHub Releases page (or add via **Obtainium**).
2. Verify the file size (`19,751,318` bytes) and SHA-256 (`304930a35bc60196502c068fd0bca5a59a816ad60a80299abc05cc357b848fb3`).
3. Tap the APK to install (allow **"Install unknown apps"** for your browser/file manager if prompted).

---

## 5. Mandatory Post-Install Configuration on Phone

1. **Allow Restricted Settings (Android 13 / 14 / 15):**
   - Open the app and tap **Enable Notification Access**.
   - If Android displays *"Restricted setting"*: go to **Settings -> Apps -> Multi-App Auto-Responder**, tap the **three dots (`⋮`)** in the top-right corner, tap **Allow restricted settings**, and authenticate with your PIN or fingerprint.
2. **Grant Notification Access:**
   - Return to **Notification Access** and toggle **Multi-App Auto-Responder** **ON**.
3. **Disable Battery Optimization (Prevent Background Kills):**
   - Go to **Settings -> Apps -> Multi-App Auto-Responder -> Battery** and choose **Unrestricted** (or *Don't optimize*).
   - On Xiaomi/MIUI/HyperOS, Vivo, or Oppo/ColorOS: also enable **Autostart** and **Lock** the app in the Recent Apps switcher.
4. **Enter Your Own Free Gemini API Key (BYOK — Inside App UI Only):**
   - Visit `https://aistudio.google.com/app/apikey` and create a free personal Google Gemini API key.
   - Open **Multi-App Auto-Responder**, tap the **Gemini API Key** card on the dashboard, paste your key, and tap **Save**.
   - **Never** paste your API key into agent chats, environment files, or `scripts/setup_android_app.py`.
5. **Select Tone & Enable:**
   - Pick a built-in tone (*Friendly & Warm*, *Professional & Direct*, *Witty & Sarcastic*, *Chill & Casual*) or write a custom prompt, then toggle **Auto-Responder ON**.

## Supported `RemoteInput` Presets (All OFF by Default)

After installing the APK, open **Target Apps** inside the Automation Engine card and toggle ON only the apps you want to automate (all start **OFF** on fresh install and upgrade):

| App | Package ID | Notes |
|---|---|---|
| WhatsApp | `com.whatsapp` | `MessagingStyle` + `RemoteInput` |
| WhatsApp Business | `com.whatsapp.w4b` | `MessagingStyle` + `RemoteInput` |
| Telegram | `org.telegram.messenger` | Private & group chats |
| Telegram (Direct / Web APK) | `org.telegram.messenger.web` | Official direct APK |
| Signal | `org.thoughtcrime.securesms` | When message previews are enabled |
| Facebook Messenger | `com.facebook.orca` | 1:1 & group chats |
| Instagram | `com.instagram.android` | DMs only (non-DM alerts ignored) |
| Discord | `com.discord` | DMs & channel mentions |
| Slack | `com.Slack` | DMs & channel mentions |
| Google Messages (SMS/RCS) | `com.google.android.apps.messaging` | SMS/MMS/RCS |
| Microsoft Teams | `com.microsoft.teams` | Chats & channels |
| Viber | `com.viber.voip` | Message notifications |
| LINE | `jp.naver.line.android` | Quick-reply action |
| KakaoTalk | `com.kakao.talk` | When preview/reply is enabled |
| Snapchat | `com.snapchat.android` | Conditional (chat alerts with `RemoteInput`) |
| X (Twitter) | `com.twitter.android` | Conditional (DMs/mentions with `RemoteInput`) |

Any other installed app (e.g., Element, Beeper, Threema, Textra, Samsung Messages) can be added via **Pick Installed App...** or **Enter Package ID...**; notifications without an inline `RemoteInput` reply action are safely ignored.
