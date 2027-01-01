"""Shared, deterministic rules for new extractions and previously saved reels."""
import json
import re
from hashlib import sha256


CATEGORIES = [
    "Tech & AI", "Career & Business", "Finance & Investing", "Productivity & Mindset",
    "Fitness & Health", "Recipes & Food", "Learning & Books", "Design & Creativity",
    "Entertainment & Humor", "Astrology", "Spirituality", "General Knowledge",
]

# Only link to curated sites. Never turn arbitrary extracted text into a URL.
PRODUCTS = [
    ("Figma", "figma.com", "Design interfaces and interactive prototypes.", []),
    ("Canva", "canva.com", "Create graphics, presentations and social posts.", []),
    ("Notion", "notion.com", "Organise notes, projects and databases.", ["notion.so"]),
    ("ChatGPT", "chatgpt.com", "Ask questions, draft text and work with files.", ["chat gpt", "chat.openai.com"]),
    ("Claude", "claude.ai", "Write, analyse documents and code with AI.", ["claude ai"]),
    ("Perplexity", "perplexity.ai", "Research questions with cited sources.", ["perplexity ai"]),
    ("CapCut", "capcut.com", "Edit videos and add captions.", ["cap cut"]),
    ("Remove.bg", "remove.bg", "Remove backgrounds from images.", ["remove bg"]),
    ("GitHub", "github.com", "Host code and collaborate on projects.", []),
    ("Visual Studio Code", "code.visualstudio.com", "Edit and debug code.", ["vs code", "vscode"]),
    ("Descript", "descript.com", "Edit audio and video through transcripts.", []),
    ("Google Gemini", "gemini.google.com", "Work with text and images using AI.", ["gemini ai"]),
    ("Framer", "framer.com", "Design and publish websites.", []),
    ("Midjourney", "midjourney.com", "Generate images from prompts.", []),
    ("LinkedIn", "linkedin.com", "Find jobs and connect with people in your field.", []),
    ("Naukri.com", "naukri.com", "Find jobs and manage your candidate profile.", ["Naukri", "Naukri app"]),
    ("Photopea", "photopea.com", "Edit images and layered design files in a browser.", []),
    ("ReelDex", "reeldex-io.vercel.app", "Search, organise and revisit saved reels.", ["reeldex.io"]),
    ("YouTube", "youtube.com", "Watch and share videos.", []),
    ("React", "react.dev", "Build interfaces with reusable components.", ["React.js", "ReactJS"]),
    ("React Bits", "reactbits.dev", "Browse animated React components.", ["React Bits (reactbits.dev)"]),
    ("React Spring", "react-spring.dev", "Animate React interfaces with spring physics.", ["react-spring"]),
    ("Node.js", "nodejs.org", "Run JavaScript outside a browser.", ["NodeJS"]),
    ("Next.js", "nextjs.org", "Build full-stack React applications.", ["NextJS"]),
    ("shadcn/ui", "ui.shadcn.com", "Add customisable components to your app.", ["shadcn", "shadcn ui"]),
    ("GSAP", "gsap.com", "Animate elements and build scroll effects.", ["GreenSock"]),
    ("Vercel", "vercel.com", "Deploy and host web apps.", ["Vercel (hosting platform)"]),
    ("PostHog", "posthog.com", "Analyse product usage and replay visitor sessions.", []),
    ("Blender", "blender.org", "Model, animate and render 3D scenes.", []),
    ("Roblox", "roblox.com", "Play and share games.", ["Roblox (game creation platform)"]),
    ("Obsidian", "obsidian.md", "Organise and connect local Markdown notes.", []),
    ("LeetCode", "leetcode.com", "Practise programming and interview problems.", []),
    ("Git", "git-scm.com", "Track changes to source code.", []),
    ("Product Hunt", "producthunt.com", "Discover and launch new products.", []),
    ("OpenAI", "openai.com", "Explore AI models and developer tools.", []),
    ("Hugging Face", "huggingface.co", "Find and share machine learning models and datasets.", []),
    ("TypeScript", "typescriptlang.org", "Add static typing to JavaScript.", []),
    ("Y Combinator", "ycombinator.com", "Explore startup programmes and founder resources.", []),
    ("Indeed", "indeed.com", "Search for jobs and companies.", []),
    ("Wellfound", "wellfound.com", "Find jobs at startups.", []),
    ("Godly", "godly.website", "Browse website designs for inspiration.", []),
    ("Lenis", "lenis.darkroom.engineering", "Add smooth scrolling to websites.", []),
    ("footer.design", "footer.design", "Browse examples of website footers.", []),
    ("21st.dev", "21st.dev", "Find reusable UI components.", []),
]
ALIASES = {alias.casefold(): (name, domain, purpose)
           for name, domain, purpose, aliases in PRODUCTS
           for alias in [name, domain, *aliases]}


def key_for(text):
    return sha256(text.encode()).hexdigest()[:32]


def _entries(items):
    for entry in items if isinstance(items, list) else []:
        if isinstance(entry, str) and entry.lstrip().startswith(("{", "[")):
            try:
                entry = json.loads(entry)
            except ValueError:
                continue
        if isinstance(entry, str):
            entry = {"text": entry}
        if not isinstance(entry, dict):
            continue
        kind = str(entry.get("type", "")).lower()
        tool = kind == "app" or any(k in kind for k in ("tool", "website", "link"))
        code = not tool and ("code" in kind or "promo" in kind)
        fields = ("text", "name", "value", "title", "action", "item", "tool", "url", "code")
        text = next((entry[k].strip() for k in fields
                     if isinstance(entry.get(k), str) and entry[k].strip()), "")
        if text and not re.match(r"^(none|n/a|not mentioned)\b", text, re.I):
            yield "tool" if tool else "promo_code" if code else "step", text, {**entry, "text": text}


_ASTRO = re.compile(
    r"\b(?:astrology|astrological|astrologer|vedicastrology|horoscope|zodiac|jyotish|kundali|kundli|"
    r"nakshatra|rahu|ketu|mah[a]?dasha|natal chart|birth chart|planetary transit|numerology)\b"
    r"|ज्योतिष|कुंडली|कुण्डली|राहु(?!ल)|केतु|नक्षत्र", re.I)
_FAITH = re.compile(
    r"\b(?:shloka|chalisa|sahasranama|bhakti|devotional|hanuman|devotees|worship|spirituality|chant(?:ing)? (?:a |the )?mantra|shri ram)\b"
    r"|हनुमान|भक्ति|(?:मंत्र|मन्त्र)(?!ी|ालय)|श्लोक|चालीसा", re.I)
_STARTUPS = re.compile(r"\b(?:startups? (?:ideas?|opportunities|to (?:build|start)|that don['’]t exist)|business ideas?)\b", re.I)


def category_for(category, title, tags, summary):
    """Use the main subject, even for older saves made before these topics existed."""
    subject = f"{title or ''} {summary or ''}"
    topics = " ".join(t.lstrip("#") for t in tags if isinstance(t, str)) if isinstance(tags, list) else ""
    # A game, design tutorial or SaaS product about a topic can mention it in passing.
    if category in ("Music / Visual", "Entertainment & Humor") or re.search(
            r"\b(?:build|design|cod[e]?|develop|launch)(?:ing)? (?:a |an )?\w+ (?:app|website|game)\b", subject, re.I):
        return category or "General Knowledge"
    if _ASTRO.search(subject) or (_ASTRO.search(topics) and re.search(
            r"\b(?:planet|transit|houses?|saturn|venus|mars|jupiter|dasha|vedic)\b", subject, re.I)):
        return "Astrology"
    if _FAITH.search(subject):
        return "Spirituality"
    if _STARTUPS.search(subject):
        return "Career & Business"
    return category or "General Knowledge"


def display_title(title, summary):
    if not summary or not re.match(r"^(?:video|reel) by\b", title or "", re.I):
        return title
    text = re.sub(r"^(?:the (?:creator|reel|video|speaker) (?:introduces|explains|highlights|shares|shows|showcases|promotes) )",
                  "", summary.strip(), flags=re.I)
    if not text or re.match(r"^(no one really talks|short or non-verbal)", text, re.I):
        return title
    first = re.split(r"(?<=[.!?।])\s+|\n", text, maxsplit=1)[0].rstrip(".")
    if len(first) > 88:
        first = first[:87].rsplit(" ", 1)[0] + "…"
    return first[:1].upper() + first[1:] or title


# Keep real instructions like "follow the setup guide" or "save the file".
_PROMOTION = re.compile(
    r"^(?:please\s+)?(?:"
    r"(?:like|save|share|repost|bookmark|forward)(?:,?\s*(?:and|&)\s*(?:like|save|share|follow))*\s+"
    r"(?:(?:this|the|my|our|that)\s+)?(?:reel|post|video|carousel|creator['’]s (?:reel|post|video))\b|"
    r"follow\s+(?:@|me\b|us\b|for more|and comment\b|\S+ for (?:more|the upcoming)|(?:the|this|my|our)\s+(?:creator|account|page|profile|channel)\b)|"
    r"subscribe\s+(?:for |to\s+(?:my|our|this|the creator|the channel|@))|"
    r"comment\s+(?:[\"'“‘]|below\b|requesting\b|on (?:the|this) (?:reel|post|video)|.*\b(?:to get|to receive|for (?:the|a) link|in the comments|share the reel)\b)|"
    r"(?:drop|share|write)\b.*\b(?:in (?:a |the )?(?:reel )?comments?|comment box)\b|"
    r"(?:dm|message)\s+(?:me\b|us\b|the creator\b|@)|(?:like|comment|share|follow|subscribe)[.!]?$|"
    r"(?:कमेंट|कॉमेंट|फॉलो|सब्सक्राइब)\s|(?:इस |यह )?रील (?:को )?(?:सेव|शेयर))", re.I)
_PLACEHOLDER = re.compile(
    r"\b(?:unnamed|unspecified|unidentified|unknown|not (?:provided|named|specified|mentioned)|"
    r"link(?:ed)? in (?:the )?bio|website in bio|in the description)\b|"
    r"^(?:the |a |an )?(?:free |online |open.source )?(?:web browser|website|app|platform|software|"
    r"AI agents?|AI (?:coding )?tools?|insurance|water affirmations|screening call checklist|"
    r"interview reference book|kundli \(birth chart\)|\w+ technique|tool|resource|timer)[.!]?$", re.I)
_INSTRUCTION = re.compile(
    r"^(?:(?:click|tap|go to|visit|select|press|subscribe|follow|comment|send|request|download the)\s|"
    r"open\s+(?:the |a |your |this |settings\b|app\b|browser\b|file\b|terminal\b)|"
    r"instagram direct message\b|.*\bto request a\b|.*\b(?:websites?|platforms?|portals?|tools?) \(e\.g\.)", re.I)


def product_for(text):
    normalized = " ".join(text.casefold().split())
    domain = re.sub(r"^(?:https?://)?(?:www\.)?", "", normalized)
    domain = re.split(r"[?#]", domain)[0].rstrip("/")
    return ALIASES.get(normalized) or (ALIASES.get(domain) if "." in domain else None)


def supported_tool(name, evidence):
    """Accept punctuation and spacing differences, but not a substring of another name."""
    product = product_for(name)
    variants = [alias for alias, item in ALIASES.items() if item == product] if product else [name]
    for variant in variants:
        words = re.findall(r"\w+[+#]*", variant)
        if words and re.search(r"(?<!\w)" + r"[\s.-]*".join(map(re.escape, words)) + r"(?![\w+#])", evidence, re.I):
            return True
    return False


def _names(text):
    # Do not split commas in descriptions, URLs, parentheticals or company suffixes.
    parts = re.split(r"(?:,\s+(?:and\s+)?|[;\n]\s*)", text)
    if len(parts) > 1 and not re.search(r"[()]|://|,\s*(?:Inc|Ltd|LLC)\.?\b", text, re.I) and all(
            0 < len(p.split()) <= 4 and (p[:1].isupper() or "." in p or product_for(p)) for p in parts):
        return parts
    return [text]


_NUMBER = re.compile(r"\bnumber\s+(?:[1-9]\d?|one|two|three|four|five|six|seven|eight|nine|ten)\b", re.I)


def reviewed_summary(summary, speech):
    """A '10 out of 10' rating is not a count. Remove a conflicting count only for a numbered list."""
    if not summary or not re.search(r"\b10(?: out of |/)10\b", (speech or "")[:140], re.I):
        return summary
    count = len(_NUMBER.findall(speech))
    if 2 <= count < 10:
        return re.sub(r"\b(?:ten|10) (?=(?:[\w-]+ ){0,3}(?:tools|resources|websites|apps|libraries)\b)",
                      "", summary, count=1, flags=re.I)
    return summary


def _mispaired(step, sections):
    """Suppress a step if its object is repeatedly named under a different numbered tool."""
    if len(sections) < 2:
        return False
    match = re.match(r"(?:Use|Apply|Run|Install)\s+(.{2,45}?)\s+to\s+(.+)", step, re.I)
    if not match:
        return False
    own = [s for s in sections if match[1].casefold() in s[:65]]
    if len(own) != 1:
        return False
    terms = set(re.findall(r"[a-z]{5,}", match[2].casefold())) - {"using", "their", "these", "those", "other"}
    return any(term not in own[0] and any(s.count(term) >= 2 for s in sections) for term in terms)


def _candidates(items, intro):
    for kind, text, entry in _entries(items):
        if kind == "promo_code":
            yield kind, text, entry
        elif not _PROMOTION.search(text):
            if kind == "step":
                yield kind, text, entry
            elif len(text) <= 600 and not _INSTRUCTION.search(text):
                for name in _names(text):
                    if len(name) <= 200 and not _PLACEHOLDER.search(name) and not _INSTRUCTION.search(name):
                        yield kind, name, entry
    # Recover missing subjects of older tutorials. A comparison or passing mention isn't enough.
    for match in re.finditer(r"\b(?:introduction to|introduces|tutorial (?:on|for)|getting started with|how to use|install)\s+"
                             r"([\w.-]+(?: [\w.-]+){0,2}?)(?=$|[,!\n?:]|(?<=\.)\s|\s+(?:and|for|to|with|in)\b)",
                             (intro or "")[:512], re.I):
        name = match[1].rstrip(".")
        if product_for(name):
            yield "tool", name, {}


def actions(items, speech=""):
    """Produce the same actions for the detail sheet, search and the directory."""
    seen = set()
    sections = _NUMBER.split(speech.casefold())[1:] if speech and "number " in speech.casefold() else []
    for kind, text, entry in _candidates(items, speech):
        if kind != "tool":
            if kind != "step" or not _mispaired(text, sections):
                yield {"type": kind, "text": text}
            continue
        product = product_for(text)
        name = product[0] if product else text
        normalized = " ".join(name.casefold().split())
        if normalized in seen:
            continue
        seen.add(normalized)
        item = {"type": "tool", "text": name}
        purpose = entry.get("purpose") or entry.get("description")
        if isinstance(purpose, str) and purpose.strip() and text == entry.get("text"):
            item["purpose"] = purpose.strip()[:300]
        yield item


def tool_records(items, intro=""):
    """Include legacy keys internally so existing stars, tried status and chat scopes survive."""
    for kind, text, entry in _candidates(items, intro):
        if kind != "tool":
            continue
        raw = entry.get("text", text)
        legacy = "name-" + key_for(" ".join(raw.casefold().split()))
        product = product_for(text)
        if product:
            name, key, purpose = product
            website = "https://" + key + "/"
        else:
            name, key, website = text, "name-" + key_for(" ".join(text.casefold().split())), None
            purpose = entry.get("purpose") or entry.get("description")
            purpose = purpose.strip()[:300] if isinstance(purpose, str) and text == raw.strip() else None
        yield dict(key=key, name=name, website=website, purpose=purpose), legacy


def tools_for(items, intro=""):
    seen = set()
    for tool, _ in tool_records(items, intro):
        if tool["key"] not in seen:
            seen.add(tool["key"])
            yield tool
