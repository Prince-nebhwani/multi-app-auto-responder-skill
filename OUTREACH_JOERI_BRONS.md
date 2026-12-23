# Outreach Reply to Joeri Brons (Agensi.io)

> Ready-to-send email reply. Contains zero API keys, tokens, secrets, or wallet addresses.

---

**Subject:** Re: Multi-App-Auto-Responder as an agent skill, web search included

Hi Joeri,

Thanks for reaching out—listing on Agensi.io sounds like a great fit, and I'd love to get this published.

Because the original project ships an Android APK, I've expanded it into a **multi-app** notification auto-responder (**16 verified `RemoteInput` apps** — WhatsApp, Telegram, Signal, Messenger, Instagram DMs, Discord, Slack, Google Messages, Teams, Viber, LINE, KakaoTalk, Snapchat, X — plus an installed-app picker, all **OFF by default**) and repackaged its core logic into a clean, pure-instruction `SKILL.md` agent package (`multi-app-auto-responder`)—keeping the signed `v1.0.0` APK on GitHub Releases rather than bundling any binaries. Here is what the skill covers:

- **Context-aware WhatsApp reply drafting & tone presets:** Ports the app's 4 built-in personas (*Friendly & Warm*, *Professional & Direct*, *Witty & Sarcastic*, *Chill & Casual*) plus a configurable Custom Persona template and scheduled follow-up planning.
- **Prompt-injection & high-risk message guardrails:** Isolates incoming chat text, sender names, fetched pages/PDFs, and voice-note transcripts as untrusted data, rejects override/exfiltration lures, and flags OTP or payment requests for human review.
- **Optional, cost-gated Agensi hosted tools:** Uses Perplexity/Exa search for factual questions, Page/PDF fetch for shared links and documents, and ElevenLabs STT for voice notes—always pausing for explicit user cost approval first, with a zero-cost offline drafting fallback.
- **Phone & Linux companion setup:** Guides users (especially Linux desktop users who lack native desktop clients for several chat apps) through installing the free open-source `Multi-App-Auto-Responder` `v1.0.0` Android APK from GitHub, including a lightweight stdlib-only Python helper (`setup_android_app.py`) for SHA-256 verification and optional ADB installation, opt-in **Target Apps** onboarding (all off by default), and BYOK Gemini key instructions inside the app UI.

Before I finalize the submission, I had two quick questions:
1. **Agensi tool IDs:** Is there a preferred way or canonical tool ID format you recommend for referencing Perplexity, Exa, Page/PDF fetch, and ElevenLabs STT inside `SKILL.md`?
2. **Pricing & launch strategy:** I like the idea of modest `$1–$3` micro-pricing (similar to other Agensi utility skills) given the 70% creator revenue share. Since I'm based in India—where payouts go through Zoneless in USDC on Solana (with KYC, a 14-day hold, and a `$3.50` minimum rather than Stripe Connect)—would you recommend launching at `$1–$3` right away, or starting free to build installs and funnel users to the GitHub repo before enabling paid pricing?

Looking forward to your thoughts!

Best,  
Prince Nebhwani  
GitHub: https://github.com/Prince-nebhwani/Multi-App-Auto-Responder
