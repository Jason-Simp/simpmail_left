# main.py

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Union
from bs4 import BeautifulSoup
import re

app = FastAPI()

# ────────────────────────────────────────────────────────────────────────────────
# Regexes
# ────────────────────────────────────────────────────────────────────────────────

MD_LINK_RE      = re.compile(r'\[(.*?)\]\((https?://[^\s)]+)\)')
BARE_URL_RE     = re.compile(r'(?<!["\'>])\b(https?://[^\s<]+)\b')
SENTENCE_SPLIT  = re.compile(r'[\.!?]+')

# ────────────────────────────────────────────────────────────────────────────────
# Inline CSS
# ────────────────────────────────────────────────────────────────────────────────

CSS = """
body{font-family:Arial,sans-serif;background:#f4f4f4;padding:20px;color:#333}
.container{max-width:600px;margin:auto;background:#fff;padding:20px;border-radius:8px;
box-shadow:0 0 10px rgba(0,0,0,0.1)}
p{font-size:16px;line-height:1.5;margin:10px 0}
ul,li{font-size:16px;line-height:1.5;margin:10px 0;padding-left:20px}
a{color:#007bff;text-decoration:none}a:hover{text-decoration:underline}
"""

# ────────────────────────────────────────────────────────────────────────────────
# Helpers
# ────────────────────────────────────────────────────────────────────────────────

def replace_markdown_links(text: str) -> str:
    text = MD_LINK_RE.sub(r'<a href="\2" target="_blank">\1</a>', text)
    text = BARE_URL_RE.sub(r'<a href="\1" target="_blank">\1</a>', text)
    return text

def embed_links(text: str, link_map: dict) -> str:
    for anchor, url in list(link_map.items()):
        pat = re.compile(re.escape(anchor))
        new_text, count = pat.subn(f'<a href="{url}" target="_blank">{anchor}</a>', text, count=1)
        if count:
            del link_map[anchor]
            text = new_text
    return text

def count_sentences(html: str) -> int:
    raw = BeautifulSoup(html, "html.parser").get_text(" ")
    return sum(1 for part in SENTENCE_SPLIT.split(raw) if part.strip())

def validate_structure(html: str, min_sentences: int = 2) -> (bool, str):
    soup = BeautifulSoup(html, "html.parser")
    paras = soup.find_all("p")

    # Greeting
    if not soup.find("p", class_="greeting"):
        return False, "Missing greeting."

    # Sentences
    if count_sentences(html) < min_sentences:
        return False, "Not enough sentences."

    # Link
    if not soup.find("a"):
        return False, "Missing web link."

    # Approved closings
    closings = {
        "sincerely", "best regards", "kind regards", "warm regards",
        "regards", "best wishes", "all the best", "thank you",
        "thanks again", "many thanks", "with appreciation",
        "appreciatively", "respectfully", "respectfully yours",
        "yours truly", "cheers", "take care",
        "looking forward to your response", "thanks for your time",
        "have a great day"
    }
    close_idxs = []
    for i, p in enumerate(paras):
        txt = p.get_text().strip().lower()
        if any(txt == f"{c}," or txt == f"{c}!" for c in closings):
            close_idxs.append(i)
    if not close_idxs:
        return False, "Missing or unapproved closing."

    # Signature must follow closing
    if len(paras) <= close_idxs[-1] + 1:
        return False, "Missing signature."

    return True, "OK"

# ────────────────────────────────────────────────────────────────────────────────
# Models
# ────────────────────────────────────────────────────────────────────────────────

class EmailSection(BaseModel):
    type: str
    content: Optional[str] = None
    items: Optional[List[str]] = None

class DynamicEmailPayload(BaseModel):
    subject: Optional[str] = None
    content: List[EmailSection]
    closing: Optional[str] = None
    signature: Optional[Union[str, List[str]]] = None

# ────────────────────────────────────────────────────────────────────────────────
# Endpoint
# ────────────────────────────────────────────────────────────────────────────────

@app.post("/format-email-dynamic")
async def format_email_dynamic(email: DynamicEmailPayload):
    # 1) collect any pipe‐links
    link_map = {}
    filtered = []
    for sec in email.content:
        t = sec.type.lower()
        if t in ("web_link", "web_links") and sec.items:
            for i in sec.items:
                if "|" in i:
                    a, u = i.split("|", 1)
                    link_map[a.strip()] = u.strip()
        else:
            filtered.append(sec)

    # 2) build HTML
    parts = [f"<html><head><style>{CSS}</style></head><body><div class='container'>"]
    for sec in filtered:
        st = sec.type.lower()

        if st == "greeting" and sec.content:
            parts.append(f'<p class="greeting">{sec.content}</p>')

        elif st == "paragraph" and sec.content:
            txt = replace_markdown_links(sec.content)
            txt = embed_links(txt, link_map)
            parts.append(f"<p>{txt}</p>")

        elif st == "bullet_points" and sec.items:
            parts.append("<ul>")
            for itm in sec.items:
                it = replace_markdown_links(itm)
                it = embed_links(it, link_map)
                parts.append(f"<li>{it}</li>")
            parts.append("</ul>")

        # fallback for any other section
        else:
            if sec.content:
                txt = replace_markdown_links(sec.content)
                txt = embed_links(txt, link_map)
                parts.append(f"<p>{txt}</p>")

    # any leftover pipe‐links
    for a, u in link_map.items():
        parts.append(f'<p><a href="{u}" target="_blank">{a}</a></p>')

    # closing & signature
    if email.closing:
        parts.append(f"<p>{email.closing}</p>")
    if email.signature:
        sig = "\n".join(email.signature) if isinstance(email.signature, list) else email.signature
        parts.append(f"<p>{sig.replace(chr(10),'<br>')}</p>")

    parts.append("</div></body></html>")
    body = "\n".join(parts)

    ok, msg = validate_structure(body)
    if not ok:
        raise HTTPException(status_code=422, detail=f"Invalid email: {msg}")

    return {"subject": email.subject or "", "body": body}
