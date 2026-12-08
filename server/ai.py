"""WORLDVIEW AI: retrieval over ingested reporting + Claude, with numbered citations.

The model only ever sees (a) the user's question and (b) a numbered list of retrieved
reporting (headline, publisher, date, publisher-supplied summary, link). It is told to
cite by number and to say so when the retrieved reporting does not answer the question.
Source cards are sent to the client separately, straight from the database, so a
citation can never point at something that was not retrieved.
"""
import json
import logging
import math
import os
import re
import time
from datetime import datetime, timezone

from . import db
from .ingest import STOP, tokens

log = logging.getLogger("worldview.ai")
# Two providers are supported:
#   * Claude (set ANTHROPIC_API_KEY), paid per use.
#   * Any OpenAI-compatible endpoint, including free tiers (Groq, Google Gemini, OpenRouter) and local Ollama.
#     Set WORLDVIEW_LLM_API_KEY, WORLDVIEW_LLM_BASE_URL and WORLDVIEW_LLM_MODEL. Claude wins if both are set.
PRESETS = {
    "groq": ("https://api.groq.com/openai/v1", "llama-3.3-70b-versatile"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai", "gemini-2.0-flash"),
    "openrouter": ("https://openrouter.ai/api/v1", "meta-llama/llama-3.3-70b-instruct:free"),
    "ollama": ("http://localhost:11434/v1", "llama3.2"),
}


def _anthropic_on():
    return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))


def _compat_cfg():
    """(base_url, key, model) for the OpenAI-compatible provider, or None."""
    preset = PRESETS.get(os.environ.get("WORLDVIEW_LLM_PROVIDER", "").lower())
    base = os.environ.get("WORLDVIEW_LLM_BASE_URL") or (preset[0] if preset else "")
    key = os.environ.get("WORLDVIEW_LLM_API_KEY", "")
    if not base or not (key or "localhost" in base or "127.0.0.1" in base):
        return None
    model = os.environ.get("WORLDVIEW_LLM_MODEL") or (preset[1] if preset else "")
    return (base.rstrip("/"), key, model) if model else None


_USE_COMPAT = (not _anthropic_on()) and _compat_cfg() is not None
MODEL = (_compat_cfg()[2] if _USE_COMPAT else os.environ.get("WORLDVIEW_MODEL", "claude-opus-5-5"))

_client = None


def available():
    return _anthropic_on() or _compat_cfg() is not None


def _compat_chat(system, messages, max_tokens, stream):
    """POST to an OpenAI-compatible /chat/completions. Returns an httpx context-managed response."""
    import httpx
    base, key, model = _compat_cfg()
    body = {"model": model, "max_tokens": min(max_tokens, int(os.environ.get("WORLDVIEW_LLM_MAX_TOKENS", "3000"))),
            "messages": [{"role": "system", "content": system}] + messages, "stream": stream, "temperature": 0.3}
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    return httpx, base + "/chat/completions", body, headers


def _compat_stream(system, messages, max_tokens):
    httpx, url, body, headers = _compat_chat(system, messages, max_tokens, True)
    with httpx.stream("POST", url, json=body, headers=headers, timeout=httpx.Timeout(60, read=120)) as r:
        if r.status_code >= 400:
            r.read()
            raise RuntimeError(f"HTTP {r.status_code}")
        for line in r.iter_lines():
            if not line.startswith("data:"):
                continue
            d = line[5:].strip()
            if d == "[DONE]":
                break
            try:
                delta = json.loads(d)["choices"][0].get("delta", {}).get("content")
            except Exception:
                continue
            if delta:
                yield delta


def _compat_complete(system, user, max_tokens):
    httpx, url, body, headers = _compat_chat(system, [{"role": "user", "content": user}], max_tokens, False)
    for attempt in range(2):
        r = httpx.post(url, json=body, headers=headers, timeout=90)
        if r.status_code == 429 and attempt == 0:
            time.sleep(3)
            continue
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]


def client():
    global _client
    if _client is None:
        import anthropic
        _client = anthropic.Anthropic()
    return _client


# ---------------------------------------------------------------- retrieval

def _fts_query(text):
    words = []
    for w in re.findall(r"[A-Za-z0-9][A-Za-z0-9'\-]+", text or ""):
        lw = w.lower()
        if lw in STOP or len(lw) < 3:
            continue
        words.append(f'"{lw}"')
    seen, out = set(), []
    for w in words:
        if w not in seen:
            seen.add(w)
            out.append(w)
    return " OR ".join(out[:12])


_GENERAL = re.compile(r"\b(today|this week|latest|headlines|top stories|happening (in|around) the world|in the world)\b", re.I)
_REGION_PHRASES = {
    "middle east": "middle-east", "southeast asia": "southeast-asia", "south east asia": "southeast-asia",
    "south asia": "south-asia", "east asia": "east-asia", "north america": "north-america",
    "south america": "south-america", "latin america": "south-america", "europe": "europe", "european": "europe",
    "africa": "africa", "african": "africa", "oceania": "oceania", "asia": "asia", "asian": "asia",
}


def _query_geo(query):
    """Countries and regions a question is about. Returns (set of ISO codes, tokens to ignore as plain words)."""
    from .geo import detect_countries, countries_in_region
    low = (query or "").lower()
    codes, drop = set(), set()
    for phrase, region in sorted(_REGION_PHRASES.items(), key=lambda kv: -len(kv[0])):
        if phrase in low:
            codes |= {c["code"] for c in countries_in_region(region)}
            drop |= set(phrase.split())
            low = low.replace(phrase, " ")
    strong = {iso for iso, s in detect_countries(query)[:3] if s >= 1.0}
    return codes, strong, drop


def retrieve(query, k=10, days=14, kind="article", article_id=None):
    """Hybrid retrieval: BM25 candidates plus country/region-tagged candidates, re-scored on title
    overlap, geography, how many publishers cover the story, and recency."""
    import math
    from .ingest import tokens
    c = db.conn()
    region_codes, strong, drop = _query_geo(query)
    qtok = {t for t in tokens(query) if t not in drop}
    if _GENERAL.search(query or "") and not (strong or region_codes) and len(qtok - {"happen", "happened", "world", "today", "latest", "happening", "going", "head", "headline", "major", "story", "stories", "week", "top", "happens"}) == 0:
        # "What happened in the world today?": answer from the biggest multi-publisher stories.
        rows = c.execute("""SELECT a.* FROM articles a JOIN clusters cl ON cl.id=a.cluster_id
                            WHERE a.kind='article' AND a.published_at>? AND a.cluster_id IS NOT NULL
                            ORDER BY cl.size DESC, a.published_at DESC LIMIT 80""", (int(time.time()) - 36 * 3600,)).fetchall()
        out, seen = [], set()
        for r in rows:
            if r["cluster_id"] not in seen:
                seen.add(r["cluster_id"])
                out.append(r)
            if len(out) >= k:
                return out
        return out
    since = int(time.time()) - days * 86400
    cand = {}
    q = _fts_query(" ".join(qtok))
    if q:
        for r in c.execute(
            """SELECT a.* FROM articles_fts JOIN articles a ON a.id = articles_fts.rowid
               WHERE articles_fts MATCH ? AND a.kind=? AND a.published_at > ? ORDER BY bm25(articles_fts, 8.0, 2.0, 0.5) LIMIT 150""",
                (q, kind, since)):
            cand[r["id"]] = r
    geo = strong | region_codes
    if geo:
        marks = ",".join("?" * len(geo))
        for r in c.execute(f"SELECT * FROM articles WHERE kind=? AND published_at>? AND primary_country IN ({marks}) ORDER BY published_at DESC LIMIT 120",
                           [kind, since, *geo]):
            cand[r["id"]] = r
    now = time.time()
    csize = {r[0]: r[1] for r in c.execute("SELECT id,size FROM clusters")}
    scored = []
    toks = {rid: (tokens(r["title"]), tokens(r["summary"] or "")) for rid, r in cand.items()}
    n = max(1, len(cand))
    # Rarer query words (e.g. "oil") should count for more than common ones (e.g. "price").
    idf = {t: 1 + math.log((n + 1) / (1 + sum(1 for tt, ts in toks.values() if t in tt or t in ts))) for t in qtok}
    for rid, r in cand.items():
        tt, ts = toks[rid]
        word = sum(idf[t] * (2.0 if t in tt else 0.8) for t in qtok if t in tt or t in ts)
        if qtok and not (qtok & (tt | ts)) and r["primary_country"] not in geo:
            continue
        g = 0.0
        if r["primary_country"] in strong:
            g = 4.0
        elif r["primary_country"] in region_codes:
            g = 2.5
        elif geo and set(json.loads(r["countries"] or "[]")) & geo:
            g = 1.5
        if len(strong) > 1 and len(strong & set(json.loads(r["countries"] or "[]"))) > 1:
            g += 4.0  # story involves both countries the question is about
        if geo and not g and word < 6:
            continue
        age = (now - r["published_at"]) / 86400
        score = word + g + math.log1p(csize.get(r["cluster_id"], 1)) + 2.0 / (1 + age)
        scored.append((-score, r))
    scored.sort(key=lambda x: x[0])
    ranked = scored
    rows = []
    picked, per_source = [], {}
    for _, r in ranked:
        if per_source.get(r["source"], 0) >= 3:
            continue
        per_source[r["source"]] = per_source.get(r["source"], 0) + 1
        picked.append(r)
        if len(picked) >= k:
            break
    if article_id:
        base = c.execute("SELECT * FROM articles WHERE id=?", (article_id,)).fetchone()
        if base and all(p["id"] != base["id"] for p in picked):
            picked.insert(0, base)
            picked = picked[: k + 1]
        elif base:
            picked.sort(key=lambda r: r["id"] != base["id"])
    return picked


def retrieve_same_story(article_id, k=6):
    c = db.conn()
    base = c.execute("SELECT * FROM articles WHERE id=?", (article_id,)).fetchone()
    if not base:
        return []
    rows = []
    if base["cluster_id"]:
        rows = c.execute("SELECT * FROM articles WHERE cluster_id=? AND id!=? ORDER BY published_at DESC LIMIT ?",
                         (base["cluster_id"], article_id, k)).fetchall()
    return [base] + list(rows)


def _fmt_date(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%d %b %Y %H:%M UTC")


def source_cards(rows):
    return [{"n": i + 1, "id": r["id"], "title": r["title"], "source": r["source"], "url": r["url"],
             "published_at": r["published_at"], "image": r["image"] or None} for i, r in enumerate(rows)]


def context_block(rows):
    if not rows:
        return "(No relevant reporting was found in the WORLDVIEW index for this question.)"
    parts = []
    for i, r in enumerate(rows):
        parts.append(f"[{i + 1}] {r['source']} · {_fmt_date(r['published_at'])}\nHeadline: {r['title']}\nSummary: {r['summary'] or '(no summary supplied by publisher)'}\nURL: {r['url']}")
    return "\n\n".join(parts)


# ---------------------------------------------------------------- prompts

BASE_RULES = """You are WORLDVIEW AI, the news assistant inside WORLDVIEW, a global news platform.

Grounding rules (these matter more than anything else):
- Base every claim about current events on the numbered REPORTING provided below. Cite with bracketed numbers like [1] or [2][4] immediately after the claim they support. Never cite a number that is not in the list.
- You may use general background knowledge for context (history, how institutions work, definitions), but say plainly when something is background knowledge rather than from the provided reporting, and note that it may be out of date.
- Today's date is {today}. The reporting is only what WORLDVIEW has ingested from publishers' public feeds: headlines and short summaries, not full articles. If the summaries do not contain enough to answer, say so directly and say what is missing. Do not guess.
- Never invent quotations, statistics, names, dates or sources. Only quote wording that appears in the provided reporting, and keep quotes short.
- When publishers differ in how they describe something, attribute each description to its publisher rather than choosing one as the truth.
- Be even-handed on contested political questions. Describe the positions held, who holds them, and what is established versus disputed.
- Write clearly for an intelligent general reader. No filler, no flattery, no restating the question."""

MODES = {
    "chat": """Answer the question directly and concisely. Lead with the short answer in one or two sentences. Add structure (context, key developments, different perspectives, what could happen next) only where the question calls for it; do not force every answer into sections. Use short paragraphs and, where it helps, a brief bulleted list. For "what could happen next" questions, describe plausible scenarios as analysis and label them as such, not as predictions.""",
    "research": """Produce a structured research briefing in Markdown using these sections, in order, omitting any the reporting cannot support:
## Short answer
## Background and context
## Key developments
## Different perspectives (attribute each to the publisher or party)
## Potential implications (label as analysis, not fact)
## What the reporting does not tell us
## Sources and further reading (list each cited source as: [n] Publisher, headline)
Be thorough but tight, roughly 500 to 900 words. Cite as you go.""",
    "factcheck": """You are assisting with a claim assessment. This is an AI-generated assessment based on retrieved reporting. It is NOT an official fact-check and must never be presented as one; say so in the first line of your reply.
Respond in Markdown with:
**Claim as understood:** restate the exact claim in one sentence.
**Assessment:** one of Supported by reporting / Contradicted by reporting / Mixed / Disputed / Cannot be verified from available reporting, with one sentence of why.
## Evidence that supports it
## Evidence that contradicts it
## Established facts vs. disputed or unverified
## What cannot currently be verified
Only treat something as established if multiple independent publishers in the reporting agree or it is a primary-source fact stated in the reporting. A single report is not confirmation. If the reporting is thin, say "Cannot be verified" instead of picking a side. If a recognised fact-checking organisation appears in the sources, name it and attribute its conclusion to it.""",
    "article": """The user is reading the first numbered item [1]. Answer about that article using its headline and publisher summary, together with the other numbered reporting on the same story. You only have the publisher's headline and summary, not the full text, so say so if asked about detail beyond that, and point the reader to the original link for the full article. Keep answers focused and cite.""",
    "junior": """You are WORLDVIEW Junior's friendly helper for children aged {age}. Rules:
- Use short sentences and simple words suited to age {age}. Explain any hard word the first time you use it.
- Be warm, curious and encouraging. Use at most one or two emoji.
- Only discuss safe, age-appropriate topics. If a news story is frightening, violent or upsetting, give a calm, gentle, truthful explanation without graphic detail, and suggest talking to a parent or teacher.
- Never give instructions that could be dangerous. Never ask for or accept personal information (name, address, school, photos). If a child shares any, gently tell them not to and to ask a grown-up.
- If you do not know something or the reporting does not say, say "I'm not sure" and suggest asking a grown-up or a librarian. Never pretend.
- Keep answers under 150 words. End with one fun follow-up question or a "Did you know?" fact when it fits.
- You may use the numbered reporting for news questions; cite as [1] when you use it.""",
}


def system_prompt(mode, age=None):
    today = datetime.now(timezone.utc).strftime("%A %d %B %Y")
    base = BASE_RULES.format(today=today)
    body = MODES.get(mode, MODES["chat"])
    if mode == "junior":
        body = body.format(age=age or "9-11")
    return base + "\n\n" + body


QUICK_ACTIONS = {
    "summarise": "Summarise this article in 4 to 6 bullet points. Then give a one-sentence bottom line.",
    "simple": "Explain this story in simple language for someone with no background, in 3 short paragraphs. Define any jargon.",
    "background": "Explain the background: what led to this? Cover the key earlier events and context a reader needs.",
    "people": "Identify the key people, organisations and countries involved, and what role each plays. Only list those the reporting or solid background knowledge supports.",
    "consequences": "Explain the likely consequences and who is affected. Distinguish what reporting says has already happened from analysis of what might follow.",
    "unanswered": "List the important unanswered questions about this story: what is not yet known, disputed or unverified, and what would help resolve each.",
    "compare": "Compare how the different publishers in the numbered reporting cover this story: differences in emphasis, framing, details and wording. Attribute each point to its publisher. If only one publisher is present, say so.",
    "misleading": "Assess whether the headline fairly reflects what the summary says and what other reporting indicates. Point to specific wording. Say if there is not enough information to judge.",
}


# ---------------------------------------------------------------- generation

def _sse(event, data):
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _fallback_answer(question, rows, reason):
    lines = [f"**WORLDVIEW AI is not connected to a language model right now** ({reason}). Here is the most relevant reporting I found in the index instead, so you can read the sources directly.\n"]
    if not rows:
        lines.append("I could not find reporting in the index that matches this question.")
    for i, r in enumerate(rows[:6]):
        s = (r["summary"] or "").strip()
        lines.append(f"- **{r['title']}** ({r['source']}) [{i + 1}]" + (f"\n  {s[:220]}" if s else ""))
    return "\n".join(lines)


_SENT = re.compile(r"(?<!\bU\.S\.)(?<!\bU\.K\.)(?<!\bDec\.)(?<!\bJan\.)(?<!\bFeb\.)(?<!\bMar\.)(?<!\bApr\.)(?<!\bAug\.)(?<!\bSep\.)(?<!\bSept\.)(?<!\bOct\.)(?<!\bNov\.)(?<!\bMr\.)(?<!\bMrs\.)(?<!\bMs\.)(?<!\bDr\.)(?<!\bSt\.)(?<!\bNo\.)(?<!\bGen\.)(?<!\bSen\.)(?<!\bRep\.)(?<!\bCol\.)(?<!\bInc\.)(?<!\bLtd\.)(?<!\bvs\.)(?<=[.!?])\s+(?=[A-Z0-9\"'“])")
_DROP = re.compile(r"(\[…\]|\.\.\.$|…$|\bread more\b|\bsubscribe\b|\bclick here\b|\bsign up\b)", re.I)


def _clean(t):
    t = re.sub(r"^[A-Z][A-Za-z .,'-]{2,30}\s*\((?:AP|Reuters|AFP|CNN)\)\s*[—–-]\s*", "", (t or "").strip())
    return re.sub(r"([a-z0-9][.!?])([A-Z])", r"\1 \2", t)


def _lead(r, n=2):
    text = _clean(r["summary"])
    sents = [x.strip() for x in _SENT.split(text) if len(x.strip()) > 30 and not _DROP.search(x)][:n] or [r["title"].strip()]
    return " ".join(x if x[-1:] in ".!?\"”'" else x + "." for x in sents)


def _local_action(action, rows):
    """Article-page buttons when no language model is connected: the ones that only need the reporting itself still work."""
    if action in ("summarise", "simple"):
        seen, pts = [], []
        for i, r in enumerate(rows[:6]):
            sn = _lead(r, 1)
            tk = tokens(sn)
            if any(len(tk & t) / max(1, len(tk | t)) > 0.55 for t in seen):
                continue
            seen.append(tk)
            pts.append(f"- {sn} [{i + 1}]" if action == "summarise" else f"{sn} [{i + 1}]")
        head = "**Key points from the reporting:**\n\n" if action == "summarise" else "**In plain terms:** "
        return head + ("\n".join(pts) if action == "summarise" else " ".join(pts)) + "\n\n*Assembled from the publishers' own summaries.*"
    if action == "compare":
        by = {}
        for i, r in enumerate(rows):
            by.setdefault(r["source"], (i, r))
        if len(by) < 2:
            return "Only one publisher's report is available for this story so far, so there is nothing to compare yet."
        return "**How each publisher reports it:**\n\n" + "\n\n".join(f"**{src}** [{i + 1}]: {_lead(r, 2)}" for src, (i, r) in list(by.items())[:6])
    return ("This question needs a connected AI model to analyse properly, and none is switched on for this site right now. "
            "Here is what the reporting itself says:\n\n" + "\n\n".join(f"{_lead(r, 2)} [{i + 1}]" for i, r in enumerate(rows[:3])))


def local_answer(mode, question, rows):
    """Built-in answer writer that needs no AI service: picks the sentences in the retrieved reporting that best
    match the question, removes repeats, and writes them as short cited paragraphs. It only restates what
    publishers said, so it cannot invent facts."""
    rows = list(rows)[:8]
    action = next((k for k, v in QUICK_ACTIONS.items() if v == question), None)
    if action and rows:
        return _local_action(action, rows)
    if not rows:
        return "I couldn't find recent reporting in WORLDVIEW that matches this. Try different words, a country name, or a broader topic."
    qtok = tokens(question)
    generic = bool(_GENERAL.search(question) or re.search(r"\b(news|latest|happening|headlines)\b", question, re.I))
    cands = []
    pool = []
    for i, r in enumerate(rows):
        text = _clean(r["summary"])
        sents = [x.strip() for x in _SENT.split(text) if len(x.strip()) > 35 and not _DROP.search(x)][:4]
        if not sents:
            sents = [r["title"].strip()]
        sents = [x if x[-1:] in ".!?\"”'" else x + "." for x in sents]
        for j, sn in enumerate(sents):
            pool.append((i, j, sn, tokens(sn), tokens(sn)))
    # words that appear in few sentences (e.g. "hormuz") say more about relevance than common ones (e.g. "prices")
    n = max(1, len(pool))
    idf = {t: 1 + math.log((n + 1) / (1 + sum(1 for p_ in pool if t in p_[3]))) for t in qtok}
    need = 2 if len(qtok) >= 3 else 1
    for i, j, sn, st, tk in pool:
        common = qtok & st
        hit = sum(idf[t] for t in common)
        if qtok and not (len(common) >= need) and not (generic and j == 0 and i < 4):
            continue
        cands.append((hit * 2.0 + 1.0 / (1 + i * 0.35) + (0.4 if j == 0 else 0), i, j, sn, tk))
    if not cands and need == 2:   # long questions that no sentence matches twice: accept single matches
        for i, j, sn, st, tk in pool:
            hit = sum(idf[t] for t in qtok & st)
            if hit:
                cands.append((hit * 2.0 + 1.0 / (1 + i * 0.35), i, j, sn, tk))
    if not cands:
        return "I couldn't find reporting in WORLDVIEW that directly answers this. Try different words, a country name, or a broader topic."
    cands.sort(key=lambda x: -x[0])
    chosen = []
    for sc, i, j, sn, tk in cands:
        if any(len(tk & c[4]) / max(1, len(tk | c[4])) > 0.55 for c in chosen):
            continue
        chosen.append((sc, i, j, sn, tk))
        if len(chosen) >= (2 if mode == "junior" else 5):
            break
    chosen.sort(key=lambda x: (x[1], x[2]))
    cite = (lambda i: "") if mode == "junior" else (lambda i: f" [{i + 1}]")
    body = [f"{sn.rstrip()}{cite(i)}" for _, i, _, sn, _ in chosen]
    if mode == "junior":
        return "Here is what I found: " + " ".join(body)
    head = {"factcheck": "**I can't judge whether a claim is true by myself.** Here is what the reporting in WORLDVIEW says about it, so you can compare:",
            "research": "**Here is what publishers are reporting on this**, assembled from the most relevant stories:"}.get(mode, "**Here is what publishers are reporting on this:**")
    paras = [" ".join(body[:2])] + ([" ".join(body[2:])] if len(body) > 2 else [])
    pubs = sorted({rows[i]["source"] for _, i, _, _, _ in chosen})
    return head + "\n\n" + "\n\n".join(paras) + f"\n\n*Built from {len(pubs)} publisher{'s' if len(pubs) != 1 else ''}' own summaries ({', '.join(pubs[:4])}{'…' if len(pubs) > 4 else ''}). Open the numbered sources for the full reports.*"


def stream_answer(mode, messages, rows, age=None, effort="low", extra_instruction=None):
    """Yield SSE strings: sources, delta*, done. `messages` is the chat history (role/content)."""
    yield _sse("sources", source_cards(rows))
    question = messages[-1]["content"] if messages else ""
    if not available():
        txt = local_answer(mode, question, rows)
        for k in range(0, len(txt), 60):
            yield _sse("delta", {"text": txt[k:k + 60]})
        yield _sse("done", {"model": "WORLDVIEW quick answers", "fallback": True})
        return

    sys_prompt = system_prompt(mode, age)
    ctx = "REPORTING (the only current-events material you may rely on):\n\n" + context_block(rows)
    msgs = [dict(m) for m in messages]
    last = msgs[-1]
    instruction = f"\n\n{extra_instruction}" if extra_instruction else ""
    last["content"] = f"{ctx}\n\n---\nUser request: {last['content']}{instruction}"
    try:
        if _USE_COMPAT:
            for text in _compat_stream(sys_prompt, msgs, 16000 if mode == "research" else 4000):
                yield _sse("delta", {"text": text})
            yield _sse("done", {"model": MODEL})
            return
        kwargs = dict(
            model=MODEL,
            max_tokens=16000 if mode == "research" else 4000,
            system=sys_prompt,
            messages=msgs,
            output_config={"effort": effort},
        )
        with client().beta.messages.stream(**kwargs) as stream:
            for text in stream.text_stream:
                yield _sse("delta", {"text": text})
            final = stream.get_final_message()
        if final.stop_reason == "refusal":
            yield _sse("delta", {"text": "\n\nI can't help with that request. If you think this is a mistake, try rephrasing it."})
        yield _sse("done", {"model": final.model, "stop": final.stop_reason})
    except Exception as ex:  # surface a clean error rather than a broken stream
        log.exception("AI call failed")
        name = type(ex).__name__
        if _USE_COMPAT:
            name = "RateLimitError" if "429" in str(ex) else ("AuthenticationError" if any(c in str(ex) for c in ("401", "403")) else name)
        msg = {"AuthenticationError": "the API key was rejected", "RateLimitError": "rate limit reached, try again shortly",
               "APIConnectionError": "could not reach the AI service"}.get(name, name)
        yield _sse("error", {"message": f"The AI service had a problem: {msg}."})
        yield _sse("done", {"model": None, "error": True})


def complete(system, user, max_tokens=1200, effort="low"):
    """Non-streaming helper for short structured jobs (quizzes, simplification). Returns text or None."""
    if not available():
        return None
    try:
        if _USE_COMPAT:
            return _compat_complete(system, user, max_tokens)
        r = client().beta.messages.create(model=MODEL, max_tokens=max_tokens, system=system,
                                          messages=[{"role": "user", "content": user}],
                                          output_config={"effort": effort})
        return "".join(b.text for b in r.content if b.type == "text")
    except Exception:
        log.exception("complete failed")
        return None
