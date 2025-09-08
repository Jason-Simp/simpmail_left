from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, ValidationError
from typing import List, Optional, Union, Literal, Dict, Any
from bs4 import BeautifulSoup
import re, unicodedata

app = FastAPI(title="Simpmail Formatter (Balanced v2 + helpers + hardened links)")

# ───────────────────────────
# Regexes
# ───────────────────────────
# Markdown link (we’ll use a more permissive pattern in replace_links)
MD_LINK_RE   = re.compile(r'\[(.*?)\]\((https?://[^\s)]+)\)')
# Bare http(s)
BARE_URL_RE  = re.compile(r'(?<!["\'>])\b(https?://[^\s<]+)\b')
# www.* and naked domains (skip emails)
DOMAIN_RE    = re.compile(r'(?<!@)\b((?:https?://)?(?:www\.)?[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?:/[^\s<]*)?)\b')
# Sentences
SENT_SPLIT   = re.compile(r'[\.!?]+')
# Any HTML-looking tag
TAG_RE       = re.compile(r'<[a-zA-Z][\s\S]*?>')
# List leaders for text -> bullets
LIST_LEADER  = re.compile(r'^\s*(?:[-*•]|(?:\d+)[.)])\s+')

# ───────────────────────────
# Inline styles (email-safe)
# ───────────────────────────
BODY_STYLE = "margin:0;padding:0;background:#ffffff;"
WRAP_STYLE = (
    "font-family:Arial,sans-serif;"
    "font-size:16px;"
    "line-height:1.5;"
    "color:#222;"
    "padding:0 16px;"
    "max-width:600px;"
)
P_STYLE    = "margin:0 0 12px 0;"
UL_STYLE   = "margin:0 0 12px 0;padding-left:20px;"
LI_STYLE   = "margin:6px 0 6px 0;"
A_STYLE    = "color:#0b57d0;text-decoration:none;"

# ───────────────────────────
# Helpers
# ───────────────────────────
def replace_links(text: str) -> str:
    """
    Robust linkifier:
      1) Convert Markdown-style [label](url) with optional spaces.
      2) Protect converted <a>...</a> so later passes won't touch them.
      3) Linkify bare http(s)://...
      4) Linkify www.* and bare domains (prepend http://).
      5) Restore protected anchors.
    """
    # 1) Markdown links (allow spaces around url parens; allow emoji/punct in label)
    MD_ANY = re.compile(r'\[(.+?)\]\(\s*(https?://[^\s)]+)\s*\)', flags=re.UNICODE)

    def md_sub(m):
        label = m.group(1)
        url   = m.group(2)
        href  = url if url.startswith(("http://", "https://")) else "http://" + url
        return f'<a href="{href}" style="{A_STYLE}" target="_blank">{label}</a>'

    text = MD_ANY.sub(md_sub, text)

    # 2) Protect already-built anchors so later regexes don't mangle attributes/text inside
    anchor_map: Dict[str, str] = {}

    def protect(match: re.Match) -> str:
        token = f"@@ANCHOR{len(anchor_map)}@@"
        anchor_map[token] = match.group(0)
        return token

    text = re.sub(r'<a\s+[^>]*>.*?</a>', protect, text, flags=re.IGNORECASE | re.DOTALL)

    # 3) Bare http(s):// URLs
    def bare_sub(m):
        url = m.group(1)
        return f'<a href="{url}" style="{A_STYLE}" target="_blank">{url}</a>'

    text = BARE_URL_RE.sub(bare_sub, text)

    # 4) www.* and bare domains
    def dom_sub(m):
        url = m.group(1)
        href = url if url.startswith(("http://", "https://")) else "http://" + url
        return f'<a href="{href}" style="{A_STYLE}" target="_blank">{url}</a>'

    text = DOMAIN_RE.sub(dom_sub, text)

    # 5) Restore protected anchors
    for token, anchor_html in anchor_map.items():
        text = text.replace(token, anchor_html)

    return text

def sanitize_html(html_text: str) -> str:
    """
    Email-safe sanitizer:
    - Remove <script>/<style>
    - Allow common inline tags and anchors
    - Unwrap everything else so inner content survives (html/body/div/table/etc.)
    """
    soup = BeautifulSoup(html_text, "html.parser")
    dangerous = {"script", "style"}
    allowed   = {"p","br","a","ul","ol","li","b","strong","i","em","span","code"}

    for tag in soup.find_all(True):
        name = tag.name.lower()
        if name in dangerous:
            tag.decompose()
            continue
        if name in allowed:
            attrs = {}
            if name == "a" and "href" in tag.attrs:
                attrs["href"] = tag["href"]
                attrs["style"] = A_STYLE
                attrs["target"] = "_blank"
            tag.attrs = attrs
        else:
            tag.unwrap()
    return str(soup)

def summarize_counts(html_text: str):
    soup = BeautifulSoup(html_text, "html.parser")
    full_text = soup.get_text(" ").strip()
    sentences = sum(1 for part in SENT_SPLIT.split(full_text) if part.strip())

    p_count  = len(soup.find_all("p"))
    li_count = len(soup.find_all("li"))
    blocks   = p_count + li_count

    paras = [p.get_text().strip() for p in soup.find_all("p")]
    greeting_starts = ("hi","hello","hey","dear","good morning","good afternoon","good evening")
    has_greeting = any(p.lower().startswith(greeting_starts) for p in paras[:2])

    def looks_like_contact(s):
        return ("@" in s or
                re.search(r'\b\d{3}[-.\s]\d{3}[-.\s]\d{4}\b', s) or
                "www." in s or
                re.search(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b', s))
    common_closing = ("regards","thanks","thank you","cheers","best","sincerely",
                      "warmly","respectfully","yours","appreciate")
    has_signature = any(looks_like_contact(p) or any(w in p.lower() for w in common_closing) for p in paras[-3:])

    return {
        "sentences": sentences,
        "p_count": p_count,
        "li_count": li_count,
        "blocks": blocks,
        "has_greeting": has_greeting,
        "has_signature": has_signature,
        "length_chars": len(full_text),
    }

def validate(html_text: str, mode: Literal["balanced","strict","relaxed"]="balanced") -> (bool, str):
    c = summarize_counts(html_text)
    if c["length_chars"] == 0:
        return False, "Empty email."

    if mode == "relaxed":
        return True, "OK"

    if mode == "balanced":
        if not (c["sentences"] >= 2 or c["blocks"] >= 2):
            return False, "Too brief—please add more content."
        return True, "OK"

    # strict
    if not (c["sentences"] >= 3 or c["blocks"] >= 3):
        return False, "Too brief—please add more content."
    if not c["has_greeting"]:
        return False, "Missing greeting."
    if not c["has_signature"]:
        return False, "Missing signature."
    return True, "OK"

def text_to_blocks(text: str):
    text = text.replace("\r\n","\n").replace("\r","\n")
    lines = [ln.rstrip() for ln in text.split("\n")]
    blocks = []
    i = 0
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1; continue
        if LIST_LEADER.match(ln):
            items = []
            while i < len(lines) and LIST_LEADER.match(lines[i]):
                items.append(LIST_LEADER.sub("", lines[i]).strip())
                i += 1
            if items: blocks.append({"type":"ul","items":items})
            continue
        para = [ln]; i += 1
        while i < len(lines) and lines[i].strip() and not LIST_LEADER.match(lines[i]):
            para.append(lines[i]); i += 1
        blocks.append({"type":"p","text":" ".join(para).strip()})
    return blocks

# ───────────────────────────
# Models
# ───────────────────────────
class Section(BaseModel):
    type: str
    content: Optional[str] = None
    items: Optional[List[str]] = None

class Payload(BaseModel):
    subject: Optional[str] = None
    content: List[Section]
    closing: Optional[str] = None
    signature: Optional[Union[str,List[str]]] = None
    mode: Optional[Literal["balanced","strict","relaxed"]] = "balanced"

class FreePayload(BaseModel):
    subject: Optional[str] = None
    body: str
    mode: Optional[Literal["balanced","strict","relaxed"]] = "balanced"

# ───────────────────────────
# GET helpers (avoid 405 on GET)
# ───────────────────────────
@app.get("/", include_in_schema=False)
def home_redirect():
    return RedirectResponse(url="/docs", status_code=302)

@app.get("/format-email-dynamic", response_class=JSONResponse, include_in_schema=False)
def get_dynamic_example():
    example = {
        "subject":"Example subject","mode":"balanced",
        "content":[
            {"type":"greeting","content":"Hi there,"},
            {"type":"paragraph","content":"Paragraph with example.com and www.example.org/docs."},
            {"type":"paragraph","content":"Second paragraph to satisfy validation."}
        ],
        "closing":"Best regards,","signature":["Your Name","you@example.com"]
    }
    return {"message":"POST JSON here to format. See /docs.", "example": example}

@app.get("/format-email-freeform", response_class=JSONResponse, include_in_schema=False)
def get_freeform_example():
    example = {"subject":"Example subject","mode":"balanced","body":"Hello,\n\nTry example.com or https://example.org.\n\nBest,\nYou"}
    return {"message":"POST JSON with 'body' (plain text or HTML). See /docs.", "example": example}

@app.get("/format-email-freeform-html", response_class=HTMLResponse, include_in_schema=False)
def freeform_html_form():
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>Simpmail Preview</title></head>
<body style="{BODY_STYLE}"><div style="{WRAP_STYLE}">
<h3 style="margin:16px 0;">Simpmail Freeform Preview</h3>
<form onsubmit="event.preventDefault();preview();">
<textarea id="body" style="width:100%;height:200px;margin:8px 0;">Hello,

This is a quick test. Visit example.com or https://example.org/docs.

Best,
You</textarea>
<div style="margin:8px 0;">
Subject: <input id="subject" value="Quick test" />
Mode: <select id="mode"><option>balanced</option><option>strict</option><option>relaxed</option></select>
<button type="submit">Preview</button>
</div></form>
<script>
async function preview(){{
  const subject=document.getElementById('subject').value;
  const mode=document.getElementById('mode').value;
  const body=document.getElementById('body').value;
  const r=await fetch('/format-email-freeform-html',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{subject,mode,body}})}});
  const html=await r.text(); const w=window.open('about:blank','_blank'); w.document.open(); w.document.write(html); w.document.close();
}}
</script>
<p style="{P_STYLE}">Full API docs: <a href="/docs" style="{A_STYLE}">/docs</a>.</p>
</div></body></html>"""

# ───────────────────────────
# POST "/" catch-all (route freeform/structured; avoids 405 at root)
# ───────────────────────────
@app.post("/", response_class=JSONResponse)
def root_post_router(data: Dict[str, Any]):
    if "body" in data:
        try:
            payload = FreePayload(**data)
        except ValidationError as e:
            raise HTTPException(status_code=422, detail=e.errors())
        return format_email_freeform(payload)
    if "content" in data:
        try:
            payload = Payload(**data)
        except ValidationError as e:
            raise HTTPException(status_code=422, detail=e.errors())
        return format_email_dynamic(payload)
    raise HTTPException(
        status_code=422,
        detail="Unrecognized payload. Provide either {'body': '...'} for freeform or {'content': [...]} for structured."
    )

# ───────────────────────────
# Core routes
# ───────────────────────────
@app.post("/inspect")
def inspect(data: Union[Payload, FreePayload]):
    if isinstance(data, FreePayload):
        raw = (data.body or "").strip()
        if TAG_RE.search(raw):
            content_html = replace_links(raw)
            html_out = f'<html><body style="{BODY_STYLE}"><div style="{WRAP_STYLE}">{content_html}</div></body></html>'
        else:
            blocks = text_to_blocks(raw)
            parts = [f'<html><body style="{BODY_STYLE}"><div style="{WRAP_STYLE}">']
            for b in blocks:
                if b["type"] == "p":
                    parts.append(f'<p style="{P_STYLE}">{replace_links(b["text"])}</p>')
                elif b["type"] == "ul":
                    parts.append(f'<ul style="{UL_STYLE}">')
                    for it in b["items"]:
                        parts.append(f'<li style="{LI_STYLE}">{replace_links(it)}</li>')
                    parts.append('</ul>')
            parts.append("</div></body></html>")
            html_out = "\n".join(parts)
    else:
        link_map, sections = {}, []
        for sec in data.content:
            if sec.type.lower() in ("web_link","web_links") and sec.items:
                for itm in sec.items:
                    if "|" in itm:
                        a,u = itm.split("|",1)
                        link_map[a.strip()] = u.strip()
            else:
                sections.append(sec)
        html_parts = [f'<html><body style="{BODY_STYLE}"><div style="{WRAP_STYLE}">']
        for sec in sections:
            t = sec.type.lower()
            if t == "greeting" and sec.content:
                html_parts.append(f'<p data-role="greeting" style="{P_STYLE}">{sec.content}</p>')
            elif t == "paragraph" and sec.content:
                p = replace_links(sec.content)
                for a,u in list(link_map.items()):
                    p,c = re.subn(re.escape(a), f'<a href="{u}" style="{A_STYLE}" target="_blank">{a}</a>', p, 1)
                    if c: del link_map[a]
                html_parts.append(f'<p style="{P_STYLE}">{p}</p>')
            elif t == "bullet_points" and sec.items:
                html_parts.append(f'<ul style="{UL_STYLE}">')
                for itm in sec.items:
                    p = replace_links(itm)
                    html_parts.append(f'<li style="{LI_STYLE}">{p}</li>')
                html_parts.append('</ul>')
            else:
                if sec.content:
                    p = replace_links(sec.content)
                    html_parts.append(f'<p style="{P_STYLE}">{p}</p>')
        for a,u in link_map.items():
            html_parts.append(f'<p style="{P_STYLE}"><a href="{u}" style="{A_STYLE}" target="_blank">{a}</a></p>')
        if isinstance(data, Payload):
            if data.closing:
                html_parts.append(f'<p style="{P_STYLE}">{data.closing}</p>')
            if data.signature:
                sig = "\n".join(data.signature) if isinstance(data.signature,list) else data.signature
                html_parts.append(f'<p style="{P_STYLE}">{sig.replace(chr(10),"<br>")}</p>')
        html_parts.append("</div></body></html>")
        html_out = "\n".join(html_parts)
    html_out = sanitize_html(html_out)
    counts = summarize_counts(html_out)
    return {"counts": counts, "would_pass_balanced": (counts["sentences"]>=2 or counts["blocks"]>=2)}

@app.post("/format-email-dynamic")
def format_email_dynamic(data: Payload):
    link_map, sections = {}, []
    for sec in data.content:
        if sec.type.lower() in ("web_link","web_links") and sec.items:
            for itm in sec.items:
                if "|" in itm:
                    a,u = itm.split("|",1)
                    link_map[a.strip()] = u.strip()
        else:
            sections.append(sec)

    html_parts = [f'<html><body style="{BODY_STYLE}"><div style="{WRAP_STYLE}">']

    for sec in sections:
        t = sec.type.lower()
        if t == "greeting" and sec.content:
            html_parts.append(f'<p data-role="greeting" style="{P_STYLE}">{sec.content}</p>')
        elif t == "paragraph" and sec.content:
            p = replace_links(sec.content)
            for a,u in list(link_map.items()):
                p,c = re.subn(re.escape(a), f'<a href="{u}" style="{A_STYLE}" target="_blank">{a}</a>', p, 1)
                if c: del link_map[a]
            html_parts.append(f'<p style="{P_STYLE}">{p}</p>')
        elif t == "bullet_points" and sec.items:
            pre = any(bool(re.match(r'^\s*\d+[.)]\s+', i)) or unicodedata.category(i[:1]).startswith(("So","Sk")) for i in sec.items if i)
            if pre:
                for itm in sec.items:
                    p = replace_links(itm)
                    html_parts.append(f'<p style="{P_STYLE}">{p}</p>')
            else:
                html_parts.append(f'<ul style="{UL_STYLE}">')
                for itm in sec.items:
                    p = replace_links(itm)
                    html_parts.append(f'<li style="{LI_STYLE}">{p}</li>')
                html_parts.append('</ul>')
        else:
            if sec.content:
                p = replace_links(sec.content)
                html_parts.append(f'<p style="{P_STYLE}">{p}</p>')

    for a,u in link_map.items():
        html_parts.append(f'<p style="{P_STYLE}"><a href="{u}" style="{A_STYLE}" target="_blank">{a}</a></p>')

    if data.closing:
        html_parts.append(f'<p style="{P_STYLE}">{data.closing}</p>')
    if data.signature:
        sig = "\n".join(data.signature) if isinstance(data.signature, list) else data.signature
        html_parts.append(f'<p style="{P_STYLE}">{sig.replace(chr(10),"<br>")}</p>')

    html_parts.append("</div></body></html>")
    body = "\n".join(html_parts)

    body = sanitize_html(body)
    ok,msg = validate(body, mode=data.mode or "balanced")
    if not ok:
        raise HTTPException(status_code=422, detail=f"Invalid email: {msg}")
    return {"subject": data.subject or "", "body": body}

@app.post("/format-email-freeform")
def format_email_freeform(data: FreePayload):
    raw = (data.body or "").strip()
    if not raw:
        raise HTTPException(status_code=422, detail="Invalid email: Empty email body.")

    if TAG_RE.search(raw):
        content_html = replace_links(raw)
        html_out = f'<html><body style="{BODY_STYLE}"><div style="{WRAP_STYLE}">{content_html}</div></body></html>'
    else:
        blocks = text_to_blocks(raw)
        parts = [f'<html><body style="{BODY_STYLE}"><div style="{WRAP_STYLE}">']
        for b in blocks:
            if b["type"] == "p":
                parts.append(f'<p style="{P_STYLE}">{replace_links(b["text"])}</p>')
            elif b["type"] == "ul":
                parts.append(f'<ul style="{UL_STYLE}">')
                for it in b["items"]:
                    parts.append(f'<li style="{LI_STYLE}">{replace_links(it)}</li>')
                parts.append('</ul>')
        parts.append("</div></body></html>")
        html_out = "\n".join(parts)

    html_out = sanitize_html(html_out)
    ok,msg = validate(html_out, mode=data.mode or "balanced")
    if not ok:
        raise HTTPException(status_code=422, detail=f"Invalid email: {msg}")
    return {"subject": data.subject or "", "body": html_out}

@app.post("/format-email-freeform-html", response_class=HTMLResponse)
def format_email_freeform_html(data: FreePayload):
    raw = (data.body or "").strip()
    if not raw:
        raise HTTPException(status_code=422, detail="Invalid email: Empty email body.")

    if TAG_RE.search(raw):
        content_html = replace_links(raw)
        html_out = f'<html><body style="{BODY_STYLE}"><div style="{WRAP_STYLE}">{content_html}</div></body></html>'
    else:
        blocks = text_to_blocks(raw)
        parts = [f'<html><body style="{BODY_STYLE}"><div style="{WRAP_STYLE}">']
        for b in blocks:
            if b["type"] == "p":
                parts.append(f'<p style="{P_STYLE}">{replace_links(b["text"])}</p>')
            elif b["type"] == "ul":
                parts.append(f'<ul style="{UL_STYLE}">')
                for it in b["items"]:
                    parts.append(f'<li style="{LI_STYLE}">{replace_links(it)}</li>')
                parts.append('</ul>')
        parts.append("</div></body></html>")
        html_out = "\n".join(parts)

    html_out = sanitize_html(html_out)
    ok,msg = validate(html_out, mode=data.mode or "balanced")
    if not ok:
        raise HTTPException(status_code=422, detail=f"Invalid email: {msg}")
    return HTMLResponse(content=html_out)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
