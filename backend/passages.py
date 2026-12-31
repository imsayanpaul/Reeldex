"""Find short evidence within an owned reel. Never send whole search documents to the client."""
import re
import unicodedata

# Keep combining marks with their words, including Hindi and Bengali vowel signs.
WORD = re.compile(r"(?:[^\W_]|[\u0300-\u036f\u0900-\u0dff])+", re.UNICODE)
FILLER = set("""a an and are as at be by can did do does for from give how i in is it me my of on or
    please saved show that the these this to was were what when where which who why with you your
    reel reels videos video mentioned find about""".split())


def terms(text):
    words = list(dict.fromkeys(WORD.findall(text.lower())))
    return [w for w in words if w not in FILLER] or words


def _near(a, b):
    """One missing, extra, substituted or transposed letter in a longer word."""
    if abs(len(a) - len(b)) > 1 or min(len(a), len(b)) < 4:
        return False
    if len(a) > len(b):
        a, b = b, a
    i = next((i for i, ch in enumerate(a) if ch != b[i]), len(a))
    if len(a) != len(b):
        return a[i:] == b[i+1:]
    return a[i+1:] == b[i+1:] or a[i:i+2] == b[i:i+2][::-1] and a[i+2:] == b[i+2:]


def _sources(doc):
    for slide in doc.get("slides") or []:
        if isinstance(slide, dict):
            yield "slide", slide.get("text"), {"slide": slide.get("number")}
    if not doc.get("slides"):
        segments = doc.get("segments")
        if isinstance(segments, list):
            for s in segments:
                if isinstance(s, dict) and s.get("text"):
                    yield "transcript", s["text"], {"start": s.get("start", 0)}
        yield "transcript", doc.get("full_text"), {}
    yield "note", doc.get("note"), {}
    yield "caption", doc.get("caption"), {}
    for track in doc.get("music_tracks") or []:
        yield "music", f"{track.get('title', '')} {track.get('artist', '')}", {}
    for action in doc.get("action_items") or []:
        if isinstance(action, dict):
            action = " ".join(str(action[k]) for k in ("name", "text", "url", "value") if action.get(k))
        yield "tool", action, {}
    for key in ("title", "author", "summary", "category", "collection_name"):
        yield key, doc.get(key), {}
    yield "tags", " ".join(doc.get("tags") or []), {}


def _snippet(text, offset, limit=170):
    start = max(0, offset - 50)
    end = min(len(text), start + limit)
    return ("…" if start else "") + text[start:end].strip() + ("…" if end < len(text) else "")


def _offset(text, word):
    if len(word) > 2 or not word.isascii():
        return text.find(word)
    # AI should not match "said" or "email".
    found = re.search(r"(?<![a-z0-9])" + re.escape(word) + r"(?![a-z0-9])", text)
    return found.start() if found else -1


def _position(doc, passage):
    """Find the start even when a phrase spans adjacent transcript segments."""
    if passage["field"] == "transcript" and passage.get("start") is None:
        segments = doc.get("segments")
        if isinstance(segments, list):
            words = passage.get("terms") or terms(passage["text"])
            for segment in segments:
                if isinstance(segment, dict) and any(w in (segment.get("text") or "").lower() for w in words):
                    passage["start"] = segment.get("start")
                    break
    return passage


def match(doc, query, words, *, fuzzy=True):
    fields = [(kind, value.strip(), loc) for kind, value, loc in _sources(doc)
              if isinstance(value, str) and value.strip()]
    full = " ".join(text for _, text, _ in fields).lower()
    found = [w for w in words if _offset(full, w) >= 0]
    corrected = []
    if fuzzy and len(found) < len(words) and len(words) <= 8:
        vocabulary = sorted(set(WORD.findall(full)))
        for w in words:
            if w not in found and 5 <= len(w) <= 30:
                similar = next((v for v in vocabulary if _near(w, v)), None)
                if similar:
                    corrected.append(similar)
    hits = found + corrected
    if not hits:
        return None
    best = None
    for kind, text, loc in fields:
        lower = text.lower()
        offsets = [i for w in hits if (i := _offset(lower, w)) >= 0]
        if not offsets:
            continue
        phrase = lower.find(query.lower())
        score = len(offsets) * 5 + (6 if phrase >= 0 else 0) + bool(loc)
        if best is None or score > best[0]:
            best = (score, {"field": kind, "text": _snippet(text, phrase if phrase >= 0 else min(offsets)),
                            "terms": hits, **loc})
    if not best:
        return None
    score, passage = best
    return {"id": doc["id"], "score": 20 * len(found) + 12 * len(corrected) + score,
            "match": _position(doc, passage), "coverage": len(hits)}


def search_hits(documents, query):
    query = query.strip()
    words = terms(query)
    if not query:
        return []
    hits = []
    for doc in documents:
        hit = match(doc, query, words or [query.lower()])
        if hit and hit["coverage"] == len(words or [query]):
            hits.append(hit)
    return sorted(hits, key=lambda h: -h["score"])


GENERIC = set("""all any top best key list more other next else remaining overview everything
    summarize library compare suggestions some tips tip advice resources results previous above
    items answer not additional tell explain there most good few using get give recommend""".split())


def topics(text):
    return [w for w in terms(text) if w not in GENERIC and w not in FILLER and len(w) > 1]


def candidates(question, docs, history):
    query = re.sub(r"^show more results for (.+?): list any remaining.*", r"\1", question, flags=re.I)
    words = topics(query)
    if history and (not words or re.search(r"\b(these|those|them|it|that|more|next)\b", query, re.I)):
        prev = next((h.get("content") for h in reversed(history) if h.get("role") == "user"), "")
        words = list(dict.fromkeys(topics(prev or "") + words))
    if not words and not re.search(r"\b(library|all|reels|everything|overview|summarize)\b", query, re.I):
        return []
    broad = not words or set(words) <= {"tools", "tool", "websites", "apps", "sites"}
    focus = [w for w in words if w not in {"tools", "tool", "websites", "apps", "sites"}]
    ranked = []
    for doc in docs:
        hit = match(doc, query, focus or words, fuzzy=False)
        if not hit and not broad:
            continue
        if not hit and words and not doc.get("action_items"):
            continue
        ranked.append((hit["score"] if hit else 0, doc, hit["match"] if hit else None))
    ranked.sort(key=lambda entry: -entry[0])
    return ranked[:20]


def _quoted_in(quote, text):
    """Do not verify a heading alone, or a prefix cut through a word or vowel sign."""
    if quote.endswith((":", "：")):
        return False
    for match in re.finditer(re.escape(quote), text):
        after = text[match.end():match.end() + 1]
        if not after:
            return True
        if unicodedata.category(after).startswith("M"):
            continue
        if (quote[-1].isalnum() or unicodedata.category(quote[-1]).startswith("M")) and after.isalnum():
            # CJK writing does not require spaces between words.
            if not re.search(r"[\u3040-\u30ff\u3400-\u9fff]", after):
                continue
        return True
    return False


def caption_lookup(question, doc):
    """A direct request for one clearly labelled caption block needs no model."""
    question = question.casefold().strip(" ?!.।")
    label = re.sub(r"^(?:what(?:['’]?s| is| are)|give me|show me|tell me) ", "", question)
    label = re.sub(r"^(?:the )?(?:full |exact )?", "", label)
    label = re.sub(r" (?:kya hai|क्या है)$", "", label)
    if not 2 <= len(label) <= 48:
        return None
    labels = {"mantra", "मंत्र", "मन्त्र"} if label in {"mantra", "मंत्र", "मन्त्र"} else {label}
    blocks = []
    caption = (doc.get("caption") or "").strip()
    for match in re.finditer(r"(?m)^[^\w\n]*([^\n:：]{1,48})[:：]", caption):
        heading = match[1].strip()
        if heading.casefold() in labels:
            text = re.split(r"\n\s*\n", caption[match.end():], maxsplit=1)[0].strip()
            blocks.append((heading, text))
    if len(blocks) != 1:
        return None
    heading, text = blocks[0]
    if not 6 <= len(text) <= 350 or re.search(r"https?://|[<>\[\]|]", heading + text):
        return None
    # Keep the original line breaks for highlighting the exact passage in the panel.
    flat = " ".join(text.split())
    result = cited_answer(f"- **{heading}** — {flat} [S1] | {flat}", {1: doc})
    if not result["citations"]:
        return None
    result["citations"][0]["match"] = {"field": "caption", "text": text}
    return result


def cited_answer(raw, sources):
    """Only accept marked claims backed by a verbatim passage from the specified reel."""
    lines, citations, seen = [], [], {}
    def norm(value):
        return " ".join(value.lower().split())

    for line in raw.splitlines():
        if len(citations) >= 30:
            break
        parsed = re.fullmatch(r"\s*[-*]?\s*(.+?)\s*\[S(\d{1,3})\]\s*\|\s*(.+)", line)
        if not parsed:
            continue
        claim, ref, quote = parsed.groups()
        doc = sources.get(int(ref))
        quote = quote.strip(' \t"“”')
        if not doc or len(quote) < 6 or len(quote) > 350 or re.search(r"https?://|\]\(", claim):
            continue
        source = next(((kind, text, loc) for kind, text, loc in _sources(doc)
                       if isinstance(text, str) and _quoted_in(norm(quote), norm(text))), None)
        if not source:
            continue
        kind, _, loc = source
        # Keep the actual quote and its location, not an excerpt from another candidate.
        key = (doc["id"], quote)
        if key not in seen:
            seen[key] = len(citations) + 1
            citations.append({"id": doc["id"], "reel_id": doc["id"], "title": doc["title"],
                              "author": doc.get("author"), "reel_url": doc.get("reel_url"),
                              "match": _position(doc, {"field": kind, "text": quote, **loc}), **loc})
        number = seen[key]
        url = doc.get("reel_url") or ""
        label = f"Source {number}"
        if re.fullmatch(r"https://(?:www\.)?instagram\.com/(?:reels?|p|tv)/[\w-]+/?", url):
            label = f"[{label}]({url})"
        lines.append(f"- {claim} · {label}")
    if not lines:
        return {"answer": "I couldn’t verify an answer in your saved reels. Try a specific topic, creator or tool.", "citations": []}
    return {"answer": "\n".join(lines), "citations": citations}
