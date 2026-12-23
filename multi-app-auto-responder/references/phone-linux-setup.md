# Optional Reading: Multi-App Auto-Responder Companion App (Android)

> **Explicit Agreement Required:** Before suggesting or discussing unattended auto-replies, remind the user that **once turned on for an enabled app, the companion app replies to incoming messages automatically with no per-message confirmation**, and obtain their explicit agreement first.

## Overview

For users who want hands-free notification replies on Android—such as **Linux desktop users** who lack native desktop clients for several mobile messaging platforms—the **Multi-App Auto-Responder** Android app by Prince Nebhwani is an optional, separate companion project.

This skill does **not** download, install, or modify any external software. It provides drafting, triage, tone selection, prompt-injection defense, and scheduling directly inside your AI agent, and mentions the companion app purely as optional reading.

## How the Companion App Works Conceptually

- **Android `NotificationListenerService` + `RemoteInput`:** Uses Android's built-in inline notification reply mechanism (the same system interface used by smartwatches and Android Auto) rather than reverse-engineered chat protocols.
- **All Apps OFF by Default:** Every supported app starts **disabled** until the user explicitly turns it on inside the app's **Target Apps** settings.
- **Supported Messaging & Social Presets:** WhatsApp, WhatsApp Business, Telegram, Telegram Direct, Signal, Facebook Messenger, Instagram (DMs), Discord, Slack, Google Messages (SMS/RCS), Microsoft Teams, Viber, LINE, KakaoTalk, Snapchat, and X (Twitter), plus a device app picker for other apps that expose `RemoteInput` inline replies.
- **Per-App Context Isolation:** Conversations are scoped per app (`[App Name] Sender`) so contacts on different services stay separate.
- **Bring Your Own Key (BYOK):** Users configure their own personal Google Gemini API key directly inside the Android app's settings; no developer API keys are bundled, and no API keys should ever be entered into chat or scripts.
