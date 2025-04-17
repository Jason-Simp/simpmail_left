# main.py

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Union
from bs4 import BeautifulSoup
import re

app = FastAPI()

# ────────────────────────────────────────────────────────────────────────────────
# Precompiled Regex Patterns
# ────────────────────────────────────────────────────────────────────────────────

MD_LINK_RE         = re.compile(r'\[(.*?)\]\((https?://[^\s)]+)\)')
BARE_URL_RE        = re.compile(r'(?<!["\'>])\b(https?://[^\s<]+)\b')
SENTENCE_SPLIT_RE  = re.compile(r'[\.!?]+')
NUMERIC_ITEM_RE    = re.compile(r'^\s*\d+\.\s*(.*)')  # captures text after "1. "

# ────────────────────────────────────────────────────────────────────────────────
# Inline CSS
# ────────────────────────────────────────────────────────────────────────────────

CSS = """
body{font-family:Arial,sans-serif;background:#f4f4f4;padding:20px;color:#333}
.container{max-width:600px;margin:auto;background:#fff;padding:20px;border-radius:8px;
box-shadow:0 0 10px rgba(0,0,0,0.1)}
p{font-size:16px;line-height:1.5;margin:10px 0}
ul,ol,li{font-size:16px;line-height:1.5;margin:10px 0;padding-left:20px}
a{color:#007bff;text-decoration:none}a:hover{text-decoration:underline}
"""

# ────────────────────────────────────────────────────────────────────────────────
# Helper Functions
# ────────────────────────────────────────────────────────────────────────────────

def replace_markdown_links(text: str) -> str:
    text = MD_LINK_RE.sub(r'<a href="\2" target="_blank">\1</a>', text)
    text = BARE_URL_RE.sub(r'<a href="\1" target="_blank">\1</a>', text)
    return text

def embed_links(text: str, link_map: dict) -> str:
    for anchor, url in list(link_map.items()):
        pattern = re.compile(re.escape(anchor))
        replacement = f'<a href="{url}" target="_blank">{anchor}</a>'
        new_text, count = pattern.subn(replacement, text, count=1)
        if count:
            del link_map[anchor]
            text = new_text
    return text

def count_sentences(html: str) -> int:
    soup = BeautifulSoup(html, "html.parser")
    raw = soup.get_text(" ")
    parts = SENTENCE_SPLIT_RE.split(raw)
    return sum(1 for p in parts if p.strip())

def validate_email_structure(html: str, min_sentences: int = 2) -> (bool, str):
    soup = BeautifulSoup(html, "html.parser")
    paras = soup.find_all("p")

    if not soup.find("p", class_="greeting"):
        return False, "Missing greeting."
    if count_sentences(html) < min_sentences:
        return False, "Not enough sentences."
    if not soup.find("a"):
        return False, "Missing web link."

    base_closings = {
        "sincerely", "best regards", "kind regards", "warm regards",
        "regards", "best wishes", "all the best", "thank you", "thanks again",
        "many thanks", "with appreciation", "appreciatively", "respectfully",
        "respectfully yours", "yours truly", "cheers", "take care",
        "looking forward to your response", "thanks for your time", "have a great day"
    }
    close_idxs = []
    for i, p in enumerate(paras):
        txt = p.get_text().strip().lower()
        if any(txt == f"{base}," or txt == f"{base}!" for base in base_closings):
            close_idxs.append(i)
    if not close_idxs:
        return False, "Missing or unapproved closing."
    if len(paras) <= close_idxs[-1] + 1:
        return False, "Missing signature."

    return True, "OK"

# ────────────────────────────────────────────────────────────────────────────────
# Data Models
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
# Endpoint: /format-email-dynamic
# ────────────────────────────────────────────────────────────────────────────────

@app.post("/format-email-dynamic")
async def format_email_dynamic(email: DynamicEmailPayload):
    # 1) Extract pipe‑defined links
    link_map = {}
    filtered = []
    for sec in email.content:
        t = sec.type.lower()
        if t in ("web_link", "web_links") and sec.items:
            for item in sec.items:
                if "|" in item:
                    a, u = item.split("|", 1)
                    link_map[a.strip()] = u.strip()
        else:
            filtered.append(sec)

    # 2) Build HTML
    html_parts = [f"<html><head><style>{CSS}</style></head><body><div class='container'>"]

    for sec in filtered:
        st = sec.type.lower()

        # Greeting
        if st == "greeting" and sec.content:
            html_parts.append(f'<p class="greeting">{sec.content}</p>')

        # Paragraph (with possible numbered list)
        elif st == "paragraph" and sec.content:
            lines = sec.content.splitlines()
            numeric_items = []
            for line in lines:
                m = NUMERIC_ITEM_RE.match(line)
                if not m:
                    numeric_items = []
                    break
                numeric_items.append(m.group(1))
            if numeric_items:
                html_parts.append("<ol>")
                for itm in numeric_items:
                    it = replace_markdown_links(itm)
                    it = embed_links(it, link_map)
                    html_parts.append(f"<li>{it}</li>")
                html_parts.append("</ol>")
                continue

            # Regular paragraph
            txt = replace_markdown_links(sec.content)
            txt = embed_links(txt, link_map)
            html_parts.append(f"<p>{txt}</p>")

        # Bullet points
        elif st == "bullet_points" and sec.items:
            # check if items themselves are numeric
            if all(NUMERIC_ITEM_RE.match(itm) for itm in sec.items):
                html_parts.append("<ol>")
                for itm in sec.items:
                    m = NUMERIC_ITEM_RE.match(itm)
                    content = m.group(1) if m else itm
                    content = replace_markdown_links(content)
                    content = embed_links(content, link_map)
                    html_parts.append(f"<li>{content}</li>")
                html_parts.append("</ol>")
            else:
                html_parts.append("<ul>")
                for itm in sec.items:
                    it = replace_markdown_links(itm)
                    it = embed_links(it, link_map)
                    html_parts.append(f"<li>{it}</li>")
                html_parts.append("</ul>")

        # Explicit web_links
        elif st in ("web_link", "web_links") and sec.items:
            for item in sec.items:
                if "|" in item or MD_LINK_RE.search(item) or BARE_URL_RE.search(item):
                    rendered = replace_markdown_links(item)
                    rendered = embed_links(rendered, link_map)
                    html_parts.append(f"<p>{rendered}</p>")

        # Fallback
        else:
            if sec.content:
                txt = replace_markdown_links(sec.content)
                txt = embed_links(txt, link_map)
                html_parts.append(f"<p>{txt}</p>")

    # 3) Leftover pipe links
    for anchor, url in link_map.items():
        html_parts.append(f'<p><a href="{url}" target="_blank">{anchor}</a></p>')

    # 4) Closing & signature
    if email.closing:
        html_parts.append(f"<p>{email.closing}</p>")
    if email.signature:
        sig = "\n".join(email.signature) if isinstance(email.signature, list) else email.signature
        html_parts.append(f"<p>{sig.replace(chr(10),'<br>')}</p>")

    html_parts.append("</div></body></html>")
    body = "\n".join(html_parts)

    # 5) Validate
    ok, msg = validate_email_structure(body)
    if not ok:
        raise HTTPException(status_code=422, detail=f"Email structure invalid: {msg}")

    return {"subject": email.subject or "", "body": body}
git add main.py
git commit -m "Lock closing phrases to approved list"
git push origin master
