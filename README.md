<h1 align="center"><img src="frontend/public/tab.png" alt="" width="80" height="80" /><br />ReelDex</h1>

<h3 align="center">You saved it. Now find it.</h3>

<p align="center">
  Send a reel to <b>@reeldex.io</b> on Instagram or paste its link on the web.<br />
  Find the exact line, identify the song, or ask a question across your saved reels.
</p>

<p align="center">
  <a href="https://reeldex-io.vercel.app"><b>Open ReelDex</b></a> ·
  <a href="#features">Features</a> ·
  <a href="#identify-music-on-demand">Music</a> ·
  <a href="#ask-dex">Ask Dex</a> ·
  <a href="#security-and-reliability">Security</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#running-locally">Run locally</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/React_19-20232A?style=flat-square&logo=react&logoColor=61DAFB" alt="React 19" />
  <img src="https://img.shields.io/badge/Vite-646CFF?style=flat-square&logo=vite&logoColor=white" alt="Vite" />
  <img src="https://img.shields.io/badge/Tailwind_CSS_4-0F172A?style=flat-square&logo=tailwindcss&logoColor=38BDF8" alt="Tailwind CSS 4" />
  <img src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white" alt="PostgreSQL" />
  <img src="https://img.shields.io/badge/Groq-F55036?style=flat-square" alt="Groq" />
  <img src="https://img.shields.io/badge/Instagram_Graph_API-E4405F?style=flat-square&logo=instagram&logoColor=white" alt="Instagram Graph API" />
  <img src="https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white" alt="Docker" />
</p>

<p align="center">
  <a href="https://reeldex-io.vercel.app"><img src="docs/screenshots/hero.webp" alt="ReelDex vault" width="900" /></a>
</p>

## Features

| What you remember | Where to look |
| --- | --- |
| “I want the song behind that tutorial.” | [Music](#identify-music-on-demand) checks the audio, saves matches and opens a Spotify search. |
| “The creator mentioned a free design tool.” | [Tools](#tools-creators-and-saved-steps) groups mentions and links each tool to its source reels. |
| “It was written on the third slide.” | [Vault search](#your-vault) opens the matching slide or timestamp. |
| “Which interview tips came up more than once?” | [Ask Dex](#ask-dex) answers with numbered sources you can check. |
| “I only need one step from that tutorial.” | [Saved steps](#tools-creators-and-saved-steps) keeps individual tasks with a link back to the reel. |
| “I want new saves on this topic in one place.” | [Smart Collections](#collections) turns saved keywords into a group that updates automatically. |

### Identify music on demand

Open a saved reel and tap **Identify music**. Each result shows the song, artist and whether it came from a **Shazam match** or **Instagram credit**. Select a result to search Spotify. Later, search the Vault by song title or artist to find the reel again.

| If you see… | What to do |
| --- | --- |
| **Identify music** | Check several parts of the reel. If Shazam finds no match, ReelDex checks Instagram’s song credit. |
| **Check Instagram credits** | Try the published credit when no fingerprint is available, including on older saves. |
| **Choose clip** or **Scan another clip** | Select audio or video you have permission to share. Pick a section with clear music, between 2 seconds and 3 minutes, up to 40 MB. |

<details>
<summary>What gets stored and when Shazam is contacted</summary>

During transcription, ReelDex makes non-playable audio fingerprints from up to six sections of the first three minutes of available audio. The temporary audio is deleted. The fingerprints stay with the saved reel until you delete it.

Saving or opening a reel does not contact Shazam. When you request a lookup, only the fingerprints go to Shazam through [ShazamIO](https://github.com/shazamio/ShazamIO). For a file you choose, the browser extracts mono audio for temporary processing. ReelDex discards the clip and its fingerprints after the lookup.

This unofficial integration needs no paid recognition key. It can be unavailable or miss a track, especially under speech.

</details>

### Your vault

Share a reel with **@reeldex.io** or paste its link in the web app. Follow its progress in the Vault as ReelDex fetches the audio, transcribes speech and organises the result by topic. The bot sends a private link to the summary and transcript. A repeat share points back to the saved copy.

When Instagram restricts access, **Link saved** means ReelDex kept the original link. You can still organise the bookmark, add notes, open it on Instagram or retry processing. Other failures include an explanation and a link to the Vault when available.

- **Search inside a save.** Search titles, transcripts, captions, slide text, notes, tools, creators, tags and identified music. Select a highlighted match to jump to the relevant timestamp or slide when available.
- **Narrow the results.** Filter by creator, category, language, collection or local save date. Sort by relevance or date. Switch between cards and an expandable table, or select several reels to organise or delete together.
- **Pick up where you left off.** See recent saves, recently opened reels and what’s new since the last successful Vault visit in this browser. Cached results appear first and remain available if a refresh fails.
- **Rediscover older saves.** Browse related entries under **Similar reels**. The weekly **Remember these?** selection lets you snooze a suggestion for a week or dismiss it.

<p align="center"><img src="docs/screenshots/vault-cards.webp" alt="Vault cards with topic filters" width="900" /></p>

<details>
<summary>Table view and bulk actions</summary>

| Expand rows and filter categories | Select reels for a bulk action |
| --- | --- |
| ![Expandable table](docs/screenshots/vault-table.webp) | ![Bulk selection](docs/screenshots/vault-select.webp) |

</details>

### Tools, Creators and Saved steps

The Vault has four sections. **Reels** holds the original saves. The other three give you shortcuts back to them. Sort Tools and Creators by name or by the number of saved reels, highest or lowest first.

| Section | What you can do |
| --- | --- |
| **Tools** | Search by name, purpose, category or website. Star favourites, mark tools as tried, filter for untried tools and expand the source reels. Visit the tool’s website when a link is available. |
| **Creators** | Browse handles, topics, save counts and the most recent save. Use **View reels** to see what you’ve saved from that creator. |
| **Saved steps** | Bookmark a step from a reel’s checklist, tick it off when you finish and filter for unfinished steps. Open the source for context. |

### Inside a reel

Read the summary, key points, tools, links, promo codes and steps where available. Star the reel or add a private **Why I saved this** note of up to 2,000 characters.

- Read a timestamped transcript, translate it to English, copy it or download text (`.txt`) or timed subtitles (`.srt`).
- Tap **Read aloud** beside the transcript or caption. Pause, resume or stop at any time. Hindi and English use neural speech, including the English translation. The ReelDex voice service reads up to 12,000 characters in short passages and keeps no audio file. Other languages use a matching device voice or a basic server voice.
- Read extracted slide text in order. The summary indicates when it covers only some slides or just the cover and caption.
- For reels without enough speech, ReelDex can summarise the creator’s caption. A transcript needs at least five distinct words to count as speech.
- Open the original on Instagram, move the reel to a collection or retry failed processing.

<p align="center"><img src="docs/screenshots/reel-detail.webp" alt="Reel summary, key points and extracted tools" width="900" /></p>

### Ask Dex

Ask *“Which free design tools did I save, and what does each one do?”* across your Vault. Focus on a single reel, a folder or a smart collection. Select two to five completed reels to compare advice and look for disagreements.

Answers link numbered sources to saved reels. ReelDex checks that supporting excerpts appear in the cited reel. You can follow the citation to judge the creator’s advice for yourself.

**Ask this reel** can quote a clearly labelled section of the caption directly. For other questions in this view, the AI provider can receive the saved caption (up to 5,000 characters), up to 9,000 transcript characters, a relevant excerpt, slide text, the summary and action items.

Choose **Show more results** to keep looking. For supported answers, choose **Make checklist** or **Learning plan** to work through the steps. Save a chat once to keep new answers and progress across devices. Copy an answer for WhatsApp, copy Markdown or download a `.md` file.

| Ask a question | Check sources and export |
| --- | --- |
| ![Ask Dex response](docs/screenshots/ask-dex.webp) | ![Source links and export options](docs/screenshots/ask-dex-citations.webp) |

### Collections

**Folders** let you group reels by hand. Pick a name, add or remove reels individually or in bulk and get a cover from the first four thumbnails.

**Smart collections** group saves automatically by topic, creator, tool, language or search. Try a Vault search for `portfolio`, choose **Save search keywords**, then open **Collections → Smart collections → Searches**. Future matches join that group. Removing a saved search keeps the reels.

**Share a collection** by choosing up to ten completed reels in a folder. Preview the verified public originals and copy the link before closing the dialog. Recipients see public creator handles and Instagram links and can save their own copies. Removing an item hides it from the shared list. Revoking or replacing the link, or deleting the folder, stops future access through the old link. Existing copies remain.

<p align="center"><img src="docs/screenshots/collections.webp" alt="Collections with thumbnail covers" width="900" /></p>

### Your month

Review daily saves, favourite picks, frequently revisited reels and top tools in a private recap. Choose which totals to include in a downloadable PNG. The card contains only the month and selected totals and stays on your device until you share it.

### Discover

[Discover](https://reeldex-io.vercel.app/#/discover) ranks up to five public reels and five tools per UTC month. Browse all categories or choose one. Open the original on Instagram or save it to your Vault.

Rankings are opt-in and separate from your personal recap. **Join rankings** on an Instagram-linked account to count future completed saves. Each entry needs five distinct participants in the selected month and category. A person counts once per tool, even across multiple reviewed reels. **Stop participating** removes contributions across all months. Deleting a save removes its contribution too.

### Instagram DMs

Share a reel with **@reeldex.io** to get a private sign-in link. Keep that link private because it grants access to your Vault. To link an existing web vault, send the one-time code shown in ReelDex to the same chat.

Use the chat menu or type a command. After a save, quick replies let you add a note or revisit earlier reels. When prompted for search terms or a note, reply within five minutes or send `cancel`.

| Send | Result |
| --- | --- |
| `latest` or `random` | Revisit recent saves or pick one at random. |
| `search design` | Find saved reels matching a keyword. |
| `stats` or `tools` | Check your totals or browse saved tools. |
| `help` or `menu` | See available commands. |
| `note try this later` | Reply to the original share within seven days to append a private note. |
| `note #123 try this later` | Target a specific reel using its number from `latest`. |

You can also add a note while sharing one reel. Notes append up to the 2,000-character limit. If the target is unclear, the bot asks for the reel number.

### Install and read offline

Choose **Install & offline** in the Vault, then follow the install prompt or use **Add to Home Screen**. Enable offline reading separately on a trusted device. Open a reel online to refresh its stored summary.

The offline reader keeps the last 40 opened summaries and their refresh dates. Anyone using that browser profile can read them. Disabling offline access, signing out locally or changing accounts clears the summaries. Link a guest vault to Instagram before signing out to keep access. Sign-in links require a connection.

<p align="center">
  <img src="docs/screenshots/mobile-hero.webp" alt="Mobile home" width="200" />
  <img src="docs/screenshots/mobile-vault.webp" alt="Mobile Vault" width="200" />
  <img src="docs/screenshots/mobile-detail.webp" alt="Mobile reel detail" width="200" />
  <img src="docs/screenshots/mobile-ask.webp" alt="Mobile Ask Dex" width="200" />
</p>

## Architecture

```mermaid
flowchart TD
    IG[Instagram DM] -->|Signed webhook| API[FastAPI]
    Web[React web app] -->|Reel link| API
    API --> Media[Audio extraction]
    Media --> Speech[Whisper transcript]
    Speech --> Insights[Summary, steps and tools]
    Insights --> DB[(Vault)]
    Media --> Prints[Audio fingerprints]
    Prints --> DB
    Web -->|Identify music| Lookup[Music lookup]
    DB -->|Saved fingerprints| Lookup
    Lookup -->|Fingerprints only| Match[ShazamIO]
    Match -->|Matches| DB
    Web -->|Ask Dex| Ask[Retrieval and cited answers]
    DB --> Ask
    Ask --> Web
```

| Layer | Technology |
| --- | --- |
| Web | React 19, Vite, Tailwind CSS 4, Lucide, Sonner, react-markdown |
| API | FastAPI, Uvicorn, SQLAlchemy, Pydantic v2 |
| Transcription | Groq `whisper-large-v3-turbo` by default, or OpenAI `whisper-1` when only the OpenAI key is configured |
| Summaries and Ask Dex | Groq-hosted models including GPT-OSS and Qwen, with fallback models |
| Media and music | yt-dlp, FFmpeg, ShazamIO, Instagram song credits and Spotify search links |
| Storage | PostgreSQL in production, SQLite locally and automatic column migrations |
| Messaging | Instagram Graph API webhooks and DMs |
| Deployment | GitHub Actions, Vercel for the web app and audio helper, Render for the Docker API |

## Security and reliability

- The API checks ownership of reels, collections and chats. Requests for another user’s resources return `404`. Authenticated API calls carry bearer tokens in the `Authorization` header. Sign-in links are cleared from the address bar after use.
- Pairing codes require an exact match, expire after 20 minutes and work once. The webhook validates Meta’s `X-Hub-Signature-256` using a constant-time comparison. Stored message IDs prevent duplicate deliveries from creating duplicate saves or replies.
- Sign-in, pairing, saves and AI endpoints have per-IP limits. Rate-limited responses include `Retry-After`. Thumbnail fetches validate shortcodes and cap HTTPS images at 5 MB. The status endpoint exposes configuration flags only.
- Summaries and Ask Dex can try alternate models. A failed Groq transcription does not automatically switch providers. When audio is unavailable, an optional Mumbai helper can supply an Instagram media link for validation. You can retry saves with missing audio. ReelDex excludes them from the shared transcription cache.
- See [security and webhook tests](tests/test_security.py) for coverage of access checks, signatures, admin permissions and retries.

### Performance

ReelDex reuses eligible transcripts and insights for repeat saves. A processing lock prevents duplicate work. Media extraction requests audio only, model calls run on worker threads and list responses omit full transcripts.

The web app renders cached results first, lazy-loads thumbnails and loads Markdown formatting separately from the Ask Dex controls. It pauses polling in background tabs. The service worker caches the offline reader shell and logo separately from summaries.

## Running locally

Use Python 3.10+, Node.js compatible with the frontend dependencies, FFmpeg and a [Groq API key](https://console.groq.com/). See the [licence](LICENSE) for permitted use.

For Hindi and English narration, deploy `frontend/api/narrate.py` with `frontend/api/requirements.txt` on the frontend host. Set the same private `REEL_HELPER_SECRET` on both services and set `FRONTEND_URL` on the API. The voice worker downloads and verifies public [Piper](https://github.com/OHF-Voice/piper1-gpl) models once per cold instance. Hugging Face receives requests for model files only. The Docker image includes [eSpeak NG](https://github.com/espeak-ng/espeak-ng) and FFmpeg for basic playback in other languages.

- [Hindi Rasa voice](https://huggingface.co/rhasspy/piper-voices/blob/8d2c956a41f53fda9e69322732b123196795ab29/hi/hi_IN/rasa_female/medium/MODEL_CARD) uses [AI4Bharat Rasa](https://huggingface.co/datasets/ai4bharat/Rasa) by Varadhan et al. under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- [English Hi-Fi TTS voice](https://huggingface.co/rhasspy/piper-voices/blob/8d2c956a41f53fda9e69322732b123196795ab29/en/en_US/hifi_tts_92/medium/MODEL_CARD) uses [NVIDIA Hi-Fi TTS](https://www.openslr.org/109/) by Bakhturina, Lavrukhin, Ginsburg and Zhang, reader 92, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

```bash
git clone https://github.com/imsayanpaul/Reeldex.git
cd Reeldex
```

### 1. Start the API

Create a `.env` file at the repository root using [.env.example](.env.example). Keep secrets out of Git. For a basic web setup, set the Groq key.

```dotenv
GROQ_API_KEY=your_groq_key

# Optional Instagram DM bot
INSTAGRAM_PAGE_ACCESS_TOKEN=
META_VERIFY_TOKEN=
META_APP_SECRET=

# Optional Netscape-format cookies, comma-separated admin IDs and audio helper secret
INSTAGRAM_COOKIES=
ADMIN_USER_IDS=
REEL_HELPER_SECRET=
```

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000
```

On Windows PowerShell, activate the environment with `.\venv\Scripts\Activate.ps1` in place of `source venv/bin/activate`. If using the optional audio helper, configure the same `REEL_HELPER_SECRET` on Vercel.

### 2. Start the web app

In a second terminal at the project root, run the following commands.

```bash
cd frontend
npm install
VITE_API_URL=http://localhost:8000 npm run dev
```

In PowerShell, replace the last command with these two lines.

```powershell
$env:VITE_API_URL = "http://localhost:8000"
npm run dev
```

Open [localhost:5173](http://localhost:5173) and paste a reel link. Once it finishes processing, try a phrase from the transcript or open the reel’s Music section.

### 3. Run the tests

From the repository root with the virtual environment active, run the Python suite against a temporary SQLite database.

```bash
pip install -r requirements-dev.txt
pytest
```

With the frontend dependencies installed, run these checks from the repository root.

```bash
cd frontend
node --test tests/*.test.js
npm run lint
npm run build
```

## Operations

<details>
<summary>Instagram token maintenance</summary>

Use a long-lived Instagram Login token with `instagram_business_basic` and `instagram_business_manage_messages`. Commands require a configured app secret and signed incoming messages. Replies share the save confirmation delivery, deduplication and pause handling. See [Meta’s token instructions](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-instagram-login/business-login), [permissions](https://developers.facebook.com/docs/instagram/platform/instagram-api/changelog/) and [messaging limits](https://developers.facebook.com/documentation/business-messaging/instagram-messaging/changelog/).

Keep `INSTAGRAM_PAGE_ACCESS_TOKEN` stable across deployments. It identifies the renewal chain and protects the refreshed credential restored by workers at startup. The first renewal is due after 25 hours. Subsequent checks run halfway through each token lifetime, at most 30 days apart. A failed check retries after three hours. Replace an expired or revoked token in the dashboard and redeploy.

Keep the daily health workflow enabled. A `503` from `/health/instagram` can mean a missing, stale or failed check, or an approaching expiry. Look for `[Instagram Token]` in Render logs. The standard `/health` endpoint is independent. Instagram controls inbox placement and can initially route non-follower messages to Requests.

</details>

<details>
<summary>Feedback, admin controls and Discover moderation</summary>

**Feedback** collects a category, rating, message and optional contact. Accounts listed in `ADMIN_USER_IDS` can open `#/admin` for feedback filters, account activity, model usage, transcription time and guest cleanup with a dry run. Other accounts receive a `404`. Seven-day search outcomes and response votes are aggregate counters without user IDs or query text.

Use **Discover → Review listings** to review a public reel, confirm creator attribution and supply a public title, category and curated tools. Keep private titles, transcripts and DMs out of the listing. Approval requires publicly accessible Instagram metadata. Send removal requests with the original link via Feedback. Admins can select **Withdraw from all months**.

Rankings break ties by shortcode or tool domain. Qualifying results cache for up to two minutes. Opt-outs, deletions and withdrawals invalidate the cache across workers. Public checks expire after ten minutes. Entries remain hidden while their availability is uncertain. Set `DISCOVER_TEST_USER_IDS` to comma-separated account IDs for exclusions and isolate test data.

</details>

## Project structure

| Path | Responsibility |
| --- | --- |
| [backend/](backend/) | API routes, account access, processing, search, database models and Instagram messages |
| [frontend/src/components/](frontend/src/components/) | Vault, directories, reel detail, music, Ask Dex, collections, recap and Discover |
| [frontend/src/lib/](frontend/src/lib/) | API client, session, search, state and export helpers |
| [frontend/api/](frontend/api/) | Vercel audio helper |
| [tests/](tests/) and [frontend/tests/](frontend/tests/) | Backend and frontend tests |
| [.github/workflows/](.github/workflows/) | Continuous integration and scheduled checks |
| [Dockerfile](Dockerfile) and [render.yaml](render.yaml) | API packaging and hosting |

## License

**Proprietary. All rights reserved.** © 2026 Sayan Paul. This repository is public for viewing and evaluation. Copying, reuse, modification, redistribution and deployment require written permission. See [LICENSE](LICENSE) for the full terms.
