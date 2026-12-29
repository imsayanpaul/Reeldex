import os
import json
import re
from typing import Dict, Any, List, Optional
from backend.config import settings
from backend import usage

# Standardized Categories
CATEGORIES = [
    "Tech & AI",
    "Career & Business",
    "Finance & Investing",
    "Productivity & Mindset",
    "Fitness & Health",
    "Recipes & Food",
    "Learning & Books",
    "Design & Creativity",
    "Entertainment & Humor",
    "General Knowledge"
]

def clean_json_response(raw_text: str) -> Dict[str, Any]:
    """Cleans and extracts JSON payload from LLM responses."""
    text = raw_text.strip()
    # Find JSON block if wrapped in markdown code fence
    match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.DOTALL)
    if match:
        text = match.group(1)
    else:
        # Fallback to finding first { to last }
        first_brace = text.find('{')
        last_brace = text.rfind('}')
        if first_brace != -1 and last_brace != -1:
            text = text[first_brace:last_brace+1]

    try:
        return json.loads(text)
    except Exception as e:
        print(f"[JSON Parse Error]: {e}, raw text: {raw_text[:200]}")
        return {}

_PROMO_LINE = re.compile(r"^\s*(link in bio|follow\b|like (and|&) (share|save)|save (this|for later)|share (this|with)|comment below|dm me)\b", re.I)


def clean_caption(caption: Optional[str], limit: int = 1500) -> str:
    """The creator's caption without hashtags, @handles-only lines or 'link in bio' filler."""
    if not caption:
        return ""
    lines = []
    for line in caption.splitlines():
        line = re.sub(r"(?<!\w)#\w+", "", line)  # hashtags
        line = re.sub(r"\s{2,}", " ", line).strip(" .·•|-")
        if not line or _PROMO_LINE.match(line) or re.fullmatch(r"(@[\w.]+\s*)+", line):
            continue
        lines.append(line)
    return "\n".join(lines)[:limit].strip()


def caption_is_useful(caption: str) -> bool:
    """Enough real words to be worth summarising (not just emojis or a one-liner)."""
    return len(re.findall(r"[^\W\d_]{2,}", caption)) >= 6


MIN_DISTINCT_SPOKEN_WORDS = 5


def has_real_speech(transcript_text: Optional[str]) -> bool:
    """True when someone actually talks: at least 5 different words.

    A stray "you" or a background "I love you, I love you" (3 different words) isn't
    something to summarise. Counting distinct words stops a repeated phrase passing.
    """
    words = {w.lower() for w in re.findall(r"[^\W\d_]+", transcript_text or "")}
    return len(words) >= MIN_DISTINCT_SPOKEN_WORDS


def readable_title(title: Optional[str], caption: Optional[str]) -> Optional[str]:
    """Instagram often titles reels "Video by <handle>". Use the caption's first line instead."""
    if title and not re.match(r"^(video|reel) by\b", title.strip(), re.I):
        return title
    first = next((line for line in clean_caption(caption).splitlines() if re.search(r"[^\W\d_]{2,}", line)), "")
    if not first:
        return title
    return first if len(first) <= 90 else first[:87].rstrip() + "…"


def extract_reel_insights(transcript_text: str, title: Optional[str] = None, caption: Optional[str] = None, *, slides: bool = False, partial: bool = False) -> Dict[str, Any]:
    """
    Uses Groq LLaMA to generate:
    1. 2-sentence summary
    2. 3-4 Key bullet points
    3. Standardized Category
    4. 3-5 Topical Tags
    5. Action items (tools, promo codes, steps, links)
    """
    caption = clean_caption(caption)
    has_speech = has_real_speech(transcript_text)
    if not slides and not has_speech and not caption_is_useful(caption):
        return {
            "summary": "Short or non-verbal media clip.",
            "key_points": [],
            "category": "General Knowledge",
            "tags": ["#reel", "#short"],
            "action_items": []
        }

    api_key = settings.GROQ_API_KEY
    if not api_key:
        if slides:
            raise RuntimeError("Slide text saved. Configure Groq and retry to generate the summary.")
        print("[Summarizer] No GROQ_API_KEY found, returning fallback.")
        return {
            "summary": (transcript_text or caption)[:180] + "...",
            "key_points": [],
            "category": "General Knowledge",
            "tags": ["#reel"],
            "action_items": []
        }

    if slides and partial:
        source = (
            "Only the first slide (the cover) of this Instagram post could be read. The other slides were not available.\n"
            "Summarize only what the cover text and the creator's caption below actually say. "
            "Do not invent points, steps, tools or examples that are not written there. "
            "If they say little, keep the summary short and leave key_points and action_items short or empty.\n\n"
            f"Cover slide text:\n\"\"\"{transcript_text or '(none)'}\"\"\"\n"
        )
        if caption:
            source += f"\nCreator's caption (hashtags removed):\n\"\"\"{caption}\"\"\"\n"
    elif slides:
        source = f"Summarize the ideas across all numbered slides, including the final slide. Preserve specific details. Slide text follows:\n{transcript_text}"
    elif has_speech:
        source = f"""Analyze the following transcript from an Instagram Reel and extract structured insights.

Transcript:
\"\"\"{transcript_text}\"\"\"
"""
        if caption:
            source += f"""
Creator's caption (hashtags removed):
\"\"\"{caption}\"\"\"
Use the caption to fix the spelling of names, tools and websites the speaker mentions, and to add items the creator lists there.
If the caption and the transcript disagree, trust the transcript. Ignore promotional filler.
"""
    else:
        source = f"""This reel has no spoken words (music or text on screen only). The creator's caption is the only text available.
Extract structured insights from the caption. Ignore promotional filler.

Caption:
\"\"\"{caption}\"\"\"
"""

    prompt = f"""You are an elite AI knowledge extraction engine for Instagram Reels.
{source}
Video Title / Context: {title or 'Instagram Reel'}

You MUST output ONLY a valid JSON object matching this exact schema:
{{
  "summary": "Crisp, informative 2-sentence summary of the main insight.",
  "key_points": [
    "Key actionable takeaway or fact 1",
    "Key actionable takeaway or fact 2",
    "Key actionable takeaway or fact 3"
  ],
  "category": "Choose exactly ONE from: [Tech & AI, Career & Business, Finance & Investing, Productivity & Mindset, Fitness & Health, Recipes & Food, Learning & Books, Design & Creativity, Entertainment & Humor, General Knowledge]",
  "tags": ["#tag1", "#tag2", "#tag3"],
  "action_items": [
    {{"type": "tool", "text": "Exact tool or app name only", "purpose": "Short use described in the reel, or empty if unspecified"}},
    {{"type": "promo_code", "text": "Discount code / coupon if mentioned"}},
    {{"type": "step", "text": "Key rule, step or action to take"}}
  ]
}}
Do NOT output any intro or outro markdown, only the JSON block."""

    try:
        from groq import Groq
        client = Groq(api_key=api_key)
        response = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[
                {"role": "system", "content": "You are a precise JSON-only metadata extraction assistant. Output strictly valid JSON."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.2,
            max_tokens=2048,
            response_format={"type": "json_object"}
        )
        
        usage.record("insights", "openai/gpt-oss-120b", response)
        raw_content = response.choices[0].message.content
        data = clean_json_response(raw_content)
        if data and "summary" in data:
            # Validate category
            category = data.get("category", "General Knowledge")
            if category not in CATEGORIES:
                for cat in CATEGORIES:
                    if cat.lower() in category.lower():
                        data["category"] = cat
                        break
                else:
                    data["category"] = "General Knowledge"
            return data

    except Exception as e:
        print(f"[Summarizer Groq GPT-OSS Error]: {e}, trying fallback model...")
        try:
            from groq import Groq
            client = Groq(api_key=api_key)
            response = client.chat.completions.create(
                model="openai/gpt-oss-20b",
                messages=[
                    {"role": "system", "content": "Extract insights strictly in JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.2,
                max_tokens=2048,
                response_format={"type": "json_object"}
            )
            usage.record("insights", "openai/gpt-oss-20b", response)
            raw_content = response.choices[0].message.content
            data = clean_json_response(raw_content)
            if data and "summary" in data:
                return data
        except Exception as e2:
            print(f"[Summarizer Fallback Error]: {e2}")

    if slides:
        raise RuntimeError("Slide text saved. Retry to generate the summary.")

    # Both models failed or returned no summary: a plain fallback, never None
    return {
        "summary": (transcript_text or caption)[:180] + "...",
        "key_points": [],
        "category": "General Knowledge",
        "tags": ["#reel"],
        "action_items": []
    }

# Backward compatibility alias
def summarize_transcript(transcript_text: str, title: Optional[str] = None) -> tuple:
    insights = extract_reel_insights(transcript_text, title)
    return insights.get("summary", ""), insights.get("key_points", [])
