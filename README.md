<h1 align="center"><img src="frontend/public/tab.png" alt="" width="80" height="80" /><br />ReelDex</h1>

<h3 align="center">You saved it. Now find it.</h3>

<p align="center">
  A searchable second brain for Instagram Reels. Share a reel to <b>@reeldex.io</b> in a DM and it's transcribed, summarised, sorted by topic, and ready to search or ask questions about.
</p>

<p align="center">
  <a href="https://reeldex-io.vercel.app"><b>Live app</b></a> ·
  <a href="#features">Features</a> ·
  <a href="#security-and-reliability">Security</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#running-locally">Run locally</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/React_19-20232A?style=flat-square&logo=react&logoColor=61DAFB" alt="React" />
  <img src="https://img.shields.io/badge/Vite-646CFF?style=flat-square&logo=vite&logoColor=white" alt="Vite" />
  <img src="https://img.shields.io/badge/Tailwind_CSS_4-0F172A?style=flat-square&logo=tailwindcss&logoColor=38BDF8" alt="Tailwind CSS" />
  <img src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white" alt="PostgreSQL" />
  <img src="https://img.shields.io/badge/Groq-F55036?style=flat-square" alt="Groq" />
  <img src="https://img.shields.io/badge/Instagram_Graph_API-E4405F?style=flat-square&logo=instagram&logoColor=white" alt="Instagram" />
  <img src="https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white" alt="Docker" />
</p>

<p align="center">
  <a href="https://reeldex-io.vercel.app">
    <img src="docs/screenshots/hero.webp" alt="ReelDex vault" width="900" />
  </a>
</p>

## The problem

Everyone saves reels: a design tool, a recipe, an interview tip, a workout. Instagram's saved tab is a wall of thumbnails with no search, and you can't search what was *said* in a video. So finding "that free AI tool someone mentioned two months ago" means rewatching ten reels. Most of what we save never gets used.

## How ReelDex fixes it

1. **Share any reel to `@reeldex.io` in an Instagram DM**, or paste the link on the web.
2. **ReelDex pulls only the audio** and transcribes every spoken word with timestamps.
3. **AI pulls out what matters:** a title, a summary, key points, the tools and links mentioned, promo codes, and step-by-step instructions. Then it files the reel under a topic. The creator's caption is used too: it fixes misheard names, and for music-only reels with text on screen it's often where the content is.
4. **The bot replies in your DM** with the summary and a link to the reel in your vault. If a reel can't be saved, it still replies, with a link to retry it. Send a reel you've already saved and it tells you so, with a link to it.
5. **Search everything, or just ask:** *"What AI design tools have I saved?"* returns an answer that cites the exact reels it came from.

## Features

### Your vault

Returning users see recent saves and can pick up recently opened reels on the same device. The new-saves count compares successful Vault visits in that browser. A failed refresh keeps the last successful list.

Search shows cached results first, then checks the full transcript, captions, slide text, tools, creators, tags and identified music. A highlighted result can open its matching timestamp or slide. Filter by creator, language, collection, category or local save date and sort by relevance or date.

Every saved reel in one place, with search across titles, creators, tools, and anything said in the video. Filter by topic, switch between a card grid and a table with a category sidebar, and watch new reels go from *fetching* to *transcribing* to *done* live.

<p align="center"><img src="docs/screenshots/vault-cards.webp" alt="Vault card grid with topic filters" width="900" /></p>

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/vault-table.webp" alt="Table view with category filters and expandable rows" /></td>
    <td width="50%"><img src="docs/screenshots/vault-select.webp" alt="Select mode for bulk actions" /></td>
  </tr>
  <tr>
    <td align="center"><sub>Table view: category checkboxes and expandable rows</sub></td>
    <td align="center"><sub>Select mode: bulk add to a collection or delete</sub></td>
  </tr>
</table>

### Everything a reel said, on one page

Each reel has its own page:
- the summary, numbered key points, tools and links, and steps
- the full transcript with timestamps
- the creator's caption
- one-click translation to English for reels in other languages
- downloads as subtitles (`.srt`, with real timings) or `.txt`, or copy the transcript
- a button that opens the reel in the Instagram app on phones
- retry for reels that failed to process

<p align="center"><img src="docs/screenshots/reel-detail.webp" alt="Reel detail with summary, key points and tools" width="900" /></p>

### Ask Dex: chat with your saved reels

New answers use numbered sources. ReelDex checks that each supporting excerpt is present in the cited reel before displaying the claim. The accuracy of the creator's advice still needs independent verification. The admin view shows seven days of aggregate search outcomes and useful or unhelpful votes. Those counters contain no user IDs or queries.

Ask questions across your whole library in plain English.

- **Grounded answers:** every answer is built only from your own reels and links back to the videos and creators it used.
- **Show more results:** keeps digging past the first answer.
- **Export:** copy an answer formatted for WhatsApp, copy it as Markdown, or download a `.md` file.
- **Saved chats:** conversations save to your account, add new answers automatically, and can be reopened from any device.

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/ask-dex.webp" alt="Ask Dex answer" /></td>
    <td width="50%"><img src="docs/screenshots/ask-dex-citations.webp" alt="Ask Dex citations and export options" /></td>
  </tr>
  <tr>
    <td align="center"><sub>Answers grouped by topic, each item linked to its reel</sub></td>
    <td align="center"><sub>Source reels, WhatsApp / Markdown export, show more</sub></td>
  </tr>
</table>

### Discover

[Discover](https://reeldex-io.vercel.app/#/discover) shows up to five public reels and five tools per UTC calendar month, across all categories or within one. Open the original on Instagram or save a reel to your vault. Rankings are separate from your private recap.

Participation starts off. Choose **Join rankings** with an Instagram-linked account to count future completed saves. Each item needs five distinct participating accounts in the selected month and category. One person counts once per tool across all its reviewed reels. Selecting **Stop participating** removes your contributions from every month. Deleting a save removes its contribution too. Ties sort by shortcode or tool domain.

**Moderation.** Admins can open **Review listings** in Discover. Check popular links for recent candidates or paste a public reel link. Watch the original, enter a public title, choose a category and any tools from the curated directory, and confirm suitability. Approval requires logged-out Instagram metadata confirming public access and creator attribution. Never copy a vault title, transcript or DM into this form.

Send removal requests through **Feedback** with the original link. Admins can paste it into **Review listings** and choose **Withdraw from all months**. Charts cache only qualifying results for up to two minutes. Leaving, deleting, and withdrawing invalidate the cache across workers. Public checks expire after ten minutes. Expired entries stay hidden while Discover rechecks availability. Unverifiable entries stay hidden.

For QA, set `DISCOVER_TEST_USER_IDS` to a comma-separated list of ReelDex account IDs to exclude. Test data belongs in isolated databases.

### Collections

Group reels into collections such as *Design stack*, *Morning routine* or *Money moves*. Each one gets a cover made from its first four thumbnails. You can fill a collection from your saved reels, rename it, or move single reels in and out.

<p align="center"><img src="docs/screenshots/collections.webp" alt="Collections with thumbnail covers" width="900" /></p>

**Share a collection.** In a folder, choose **Share**, select up to ten completed reels, then preview the verified public originals. Create and copy the link before closing the dialog. Recipients see public creator handles and Instagram links only. They can save copies to their own vault. Anyone with the link can read it until you revoke it, replace it or delete the folder. Removing a reel from the folder hides it. Revocation cannot erase existing copies.

### Install and read offline

Choose **Install & offline** in the Vault. Use the installation prompt or the browser’s Add to Home Screen command. Enable offline reading separately on a trusted device. Open a reel online to store or refresh its summary. The offline reader shows the most recent 40 opened summaries and their refresh dates. Only the reader shell and logo are cached by the service worker. Opening a private sign-in link requires a connection.

Anyone with access to this browser profile can read the offline summaries. Turning off offline access, signing out locally or switching accounts clears them. Link a guest vault to Instagram before signing out so you can recover access.

### Made for phones

Most reels are saved on a phone, so the app is built mobile-first. It has a bottom tab bar, full-screen reel pages and a thumb-friendly chat box.

<p align="center">
  <img src="docs/screenshots/mobile-hero.webp" alt="Mobile home" width="200" />
  &nbsp;
  <img src="docs/screenshots/mobile-vault.webp" alt="Mobile vault" width="200" />
  &nbsp;
  <img src="docs/screenshots/mobile-detail.webp" alt="Mobile reel detail" width="200" />
  &nbsp;
  <img src="docs/screenshots/mobile-ask.webp" alt="Mobile Ask Dex" width="200" />
</p>

### Instagram, no password

Link your Instagram by sending a one-time code (`MIND-123456`) to `@reeldex.io` in a DM. The DM bot sends a magic link that signs you straight in. The token is removed from the address bar as soon as it's read.

**DM shortcuts.** Send `latest`, `search design`, `random`, `stats`, `tools` or `help` to @reeldex.io. Add text alongside a single reel to save a private note. Reply to the original share within seven days with `note try this later` or send `note #123 try this later` using the number from `latest`. Notes append up to a total of 2,000 characters. Ambiguous notes prompt for a reel number.

Commands require a configured Meta app secret, a signed incoming message and the existing Instagram messaging permission. Replies use the same Send API, deduplication and pause handling as save confirmations. See [Meta’s Instagram Login permissions](https://developers.facebook.com/docs/instagram/platform/instagram-api/changelog/) and [messaging limits](https://developers.facebook.com/documentation/business-messaging/instagram-messaging/changelog/).

### Reels with no talking

Music-only and text-on-screen reels are common. A reel counts as having speech only if the transcript has at least five distinct words, so background lyrics or a stray "wow" don't produce a fake summary. Without speech, the summary comes from the creator's caption, and the DM says so.

### Identify music on demand

During transcription, ReelDex creates non-playable fingerprints locally from up to six sections of the first three minutes of available audio. It stores them with the reel and deletes the temporary audio. Saving or opening a reel never contacts Shazam. Deleting a reel removes its fingerprints.

**Identify music** sends only those fingerprints to Shazam via [ShazamIO](https://github.com/shazamio/ShazamIO). If no match comes back, ReelDex checks Instagram’s song credit. This unofficial integration requires no paid key and can miss songs or become unavailable. Saved matches are searchable by song or artist.

Reels without fingerprints, including older saves and copies of those saves, offer **Check Instagram credits**. You can also use **Choose clip** with a file you can share (2 seconds to 3 minutes, up to 40 MB). The browser sends mono audio for temporary processing. ReelDex discards both the clip and its fingerprints after lookup.

### Feedback, built in

A Feedback button in the app sends a category, a rating, a message and an optional contact straight to the database, where the owner reads it in the admin panel.

### Admin panel

A private page for the owner, listed by user ID in `ADMIN_USER_IDS` (everyone else gets a 404):
- every user with their Instagram @handle, reels, collections, chats, last seen and time spent in the app
- AI usage per user: tokens for each model call and seconds of audio for Whisper
- a Feedback tab with ratings and filters
- a one-click cleanup of empty guest accounts, with a dry run first

## Security and reliability

ReelDex handles other people's Instagram accounts and libraries, so access control is enforced on the server for every request. All of it is covered by **61 automated tests** in [`tests/test_security.py`](tests/test_security.py), run by CI on every push:

- **Ownership checks on every endpoint.** Reels, collections and saved chats are scoped to the signed-in user. Guessing another reel's ID returns 404.
- **Signed webhooks.** Instagram webhook calls must carry a valid Meta `X-Hub-Signature-256` HMAC, compared in constant time. The verify handshake uses a constant-time compare too.
- **Exact-match pairing.** A pairing code links an account only if it matches exactly and hasn't expired. Codes last 20 minutes and are single use.
- **Bearer-token auth.** Tokens travel in the `Authorization` header, never in URLs. Normal requests can't create accounts.
- **Per-IP rate limits** on sign-in, pairing, saving reels and AI endpoints. Over the limit, the API returns 429 with `Retry-After`.
- **Input limits.** Requests are validated against size limits. Thumbnail requests only accept real Instagram shortcodes and only fetch HTTPS images, capped at 5 MB.
- **Locked-down server config.** API keys can't be changed over HTTP, and the status endpoint reports only true/false flags.
- **Duplicate-safe webhooks.** Meta sometimes delivers a message twice, sometimes to two workers at once. Handled message ids are recorded in the database, so each reel is saved and answered once.
- **Model fallbacks.** Transcription, insights and Ask Dex each try a chain of models, so one busy or retired model doesn't take the feature down.
- **Reels Instagram sends without sound.** Instagram withholds the sound of some reels from the API's US server, likely because of music rights. When that happens, the API asks a small secured function in Vercel's Mumbai region for the audio link, checks it points to Instagram's own media servers, then downloads and transcribes as normal. If there's still no audio, the reel is summarised from its caption, the user is told why, and sending it again reprocesses it. These copies are never reused from the shared cache. Reels with sound never touch the helper.
- **No silent failures.** A reel that fails to save still gets a DM reply with a retry link, and every rejected DM is logged with Instagram's own error (an expired access token shows up as error 190).
- **Admin access tested.** No login, a normal user, a missing admin setting and a real admin are each covered by tests.

## Performance

- **Pay once per viral reel.** If a reel was already transcribed for anyone, its transcript and insights are reused instantly with no AI calls. A lock stops two workers from processing the same reel at the same time.
- **Audio only.** `yt-dlp` pulls just the audio stream, never the full video.
- **Lean list responses.** The library list leaves out full transcripts, and collections and chat load their data in a single query instead of one per reel.
- **Non-blocking AI.** AI calls run on worker threads, so a slow model never stalls other requests.
- **Instant, quiet UI:**
  - the cached library renders immediately
  - polling every 3.5s while a reel processes and every 15s otherwise, paused in background tabs
  - no re-render when nothing has changed
  - lazy-loaded thumbnails
  - the Markdown renderer only loads when Ask Dex opens

## Architecture

```mermaid
flowchart LR
    IG[Instagram DM] -->|Meta webhook<br/>HMAC signed| API
    W[Web app<br/>React 19 · Vite · Tailwind 4] -->|Bearer token| API[FastAPI]
    API --> DL[yt-dlp<br/>audio only]
    DL --> STT[Whisper large-v3-turbo<br/>timed transcript]
    STT --> LLM[LLM insights<br/>summary · tools · topic]
    LLM --> DB[(PostgreSQL)]
    API --> DB
    API -->|reply with summary + magic link| IG
    W -->|Ask Dex| RAG[Retrieval over your reels<br/>+ LLM answer with citations]
    RAG --> DB
```

| Layer | Technology |
|---|---|
| Web | React 19, Vite, Tailwind CSS 4, lucide icons, sonner, react-markdown |
| API | FastAPI, Uvicorn, SQLAlchemy, Pydantic v2 |
| Speech to text | Whisper large-v3-turbo on Groq, with OpenAI Whisper as a fallback |
| Insights & Ask Dex | Open-weight LLMs on Groq (GPT-OSS 120B/20B, Qwen) with a fallback chain |
| Media | yt-dlp, FFmpeg |
| Data | PostgreSQL in production, SQLite locally, with automatic column migrations |
| Messaging | Instagram Graph API webhooks and DMs |
| Hosting | Vercel (web, plus the audio helper in Mumbai), Render with Docker (API) |
| CI/CD | GitHub Actions on every push; auto-deploy to Vercel and Render |

## Running locally

**Prerequisites:** Python 3.10+, Node.js 18+, FFmpeg, and a [Groq](https://console.groq.com) API key.

```bash
git clone https://github.com/imsayanpaul/Reeldex.git
cd Reeldex
```

**1. API.** Create a `.env` in the repo root:

```env
GROQ_API_KEY=your_groq_key
# Optional: only needed for the Instagram DM bot
INSTAGRAM_PAGE_ACCESS_TOKEN=your_instagram_token
META_VERIFY_TOKEN=any_random_string
META_APP_SECRET=your_meta_app_secret
# Optional: full Netscape cookie file contents, so reel downloads match what a browser gets
INSTAGRAM_COOKIES=
# Optional: comma-separated user ids that can open the admin panel at #/admin
ADMIN_USER_IDS=
# Optional: turns on the Mumbai audio helper (set the same value on Vercel)
REEL_HELPER_SECRET=
```

```bash
python -m venv venv
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000
```

### Instagram token maintenance

Use a long-lived Instagram Login token for the bot with `instagram_business_basic` and
`instagram_business_manage_messages`. Keep `INSTAGRAM_PAGE_ACCESS_TOKEN` stable across deployments.
It identifies the renewal chain and protects the refreshed credential in the database.
All workers restore it at startup. The first renewal is due 25 hours after setup, then
halfway through each new lifetime, at most 30 days apart. Failed checks retry after
three hours. A revoked or already expired token needs a new dashboard token and a redeploy.
See [Meta's token instructions](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-instagram-login/business-login).

The daily Instagram token health workflow wakes the deployed backend and checks
`/health/instagram`. A 503 means the check is missing, stale or failed, or expiry is close.
Inspect Render logs for `[Instagram Token]`. The normal `/health` check stays independent.
Keep the schedule enabled, especially if the service sleeps for long periods.

Instagram initially routes new non-follower conversations to Requests. A successful API
reply moves the chat to General. New reel senders get a brief acknowledgement before the
save starts and their personal link when it finishes.

**2. Web app**

```bash
cd frontend
npm install
VITE_API_URL=http://localhost:8000 npm run dev
```

On Windows PowerShell, run `$env:VITE_API_URL="http://localhost:8000"; npm run dev` instead. Then open http://localhost:5173 and paste a reel link to try it.

**3. Tests**

```bash
pip install -r requirements-dev.txt
pytest
```

The suite uses a throwaway SQLite database and never calls Instagram or the AI providers.

## Project structure

```
Reeldex/
├── backend/
│   ├── main.py            # App setup, CORS, startup migrations
│   ├── routes.py          # Reels, collections, Ask Dex, saved chats, webhook
│   ├── auth.py            # Bearer auth, ownership scoping, webhook signatures, rate limits, admin check
│   ├── admin.py           # Admin panel: users, AI usage, time spent, feedback, guest cleanup
│   ├── usage.py           # Per-user AI token and audio-second tracking
│   ├── models.py          # Users, reels, transcripts, collections, saved chats, feedback, usage
│   ├── downloader.py      # yt-dlp audio extraction, with ffmpeg and Mumbai helper fallbacks
│   ├── transcriber.py     # Whisper transcription with fallback
│   ├── summarizer.py      # Insights and topic classification
│   ├── search.py          # Ranking and Ask Dex retrieval
│   └── instagram_bot.py   # Webhook parsing and DM replies
├── frontend/api/          # Audio helper, a serverless function in Vercel's Mumbai region
├── frontend/src/
│   ├── components/        # Vault, reel cards & table, reel detail, collections, Ask Dex, dialogs
│   └── lib/               # API client, session, vault state hook, formatting & exports
├── tests/               # 61 security, access-control and webhook tests (pytest)
├── .github/workflows/   # CI: lint, build, startup on SQLite + Postgres, security tests
├── Dockerfile
└── render.yaml
```

## License

**Proprietary. All rights reserved.** © 2026 Sayan Paul.

The code is public so it can be viewed and evaluated, for example by recruiters. It is not open source: copying, reusing, modifying, redistributing or deploying any part of ReelDex is not allowed without written permission. See [LICENSE](LICENSE) for the full terms.
