# main.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Union
from bs4 import BeautifulSoup
import re

app = FastAPI()


# ────────────────────────────────────────────────────────────────────────────────
# Helpers: link replacement, embedding, sentence counting, validation
# ────────────────────────────────────────────────────────────────────────────────

def replace_markdown_links(text: str) -> str:
    # 1) Markdown-style: [Text](URL)
    text = re.sub(
        r'\[(.*?)\]\((https?://[^\s)]+)\)',
        r'<a href="\2" target="_blank">\1</a>',
        text
    )
    # 2) Bare URLs auto-link
    text = re.sub(
        r'(?<!["\'>])\b(https?://[^\s<]+)\b',
        r'<a href="\1" target="_blank">\1</a>',
        text
    )
    return text

def embed_links(text: str, link_map: dict) -> str:
    """
    Replace the first occurrence of each anchor in text with its <a> tag,
    removing it from link_map once embedded.
    """
    for anchor, url in list(link_map.items()):
        pattern = re.escape(anchor)
        replacement = f'<a href="{url}" target="_blank">{anchor}</a>'
        new_text, count = re.subn(pattern, replacement, text, count=1)
        if count:
            text = new_text
            del link_map[anchor]
    return text

def count_sentences(html: str) -> int:
    soup = BeautifulSoup(html, "html.parser")
    raw = soup.get_text(" ")
    parts = re.split(r'[.!?]+', raw)
    return sum(1 for p in parts if p.strip())

def validate_email_structure(html: str, min_sentences: int = 2) -> (bool, str):
    soup = BeautifulSoup(html, "html.parser")
    paragraphs = soup.find_all("p")

    # 1) Greeting: <p class="greeting">
    if not soup.find("p", class_="greeting"):
        return False, "Missing greeting."

    # 2) Minimum sentence count
    if count_sentences(html) < min_sentences:
        return False, "Not enough sentences."

    # 3) At least one <a> link
    if not soup.find("a"):
        return False, "Missing web link."

    # 4) Closing detection
    closers = [
        "cheers", "best regards", "sincerely", "regards", "yours truly",
        "best", "thanks", "thank you", "warm regards",
        "looking forward to speaking with you",
        "looking forward to your response"
    ]
    close_idxs = [
        i for i,p in enumerate(paragraphs)
        if any(c in p.get_text().lower() for c in closers)
    ]
    if not close_idxs:
        return False, "Missing closing."

    # 5) Signature: any paragraph after the last closing
    last_close = close_idxs[-1]
    if len(paragraphs) <= last_close + 1:
        return False, "Missing signature."

    return True, "OK"


# ────────────────────────────────────────────────────────────────────────────────
# Models
# ────────────────────────────────────────────────────────────────────────────────

class EmailSection(BaseModel):
    type: str                    # "greeting", "paragraph", "bullet_points", "web_link", etc.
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
    # 1) Extract and remove any web_link(s) sections into link_map
    link_map = {}
    filtered = []
    for sec in email.content:
        t = sec.type.lower()
        if t in ("web_link", "web_links") and sec.items:
            for item in sec.items:
                if "|" in item:
                    anchor, url = item.split("|", 1)
                    link_map[anchor.strip()] = url.strip()
        else:
            filtered.append(sec)

    # 2) Build the HTML structure
    html_parts = [
        "<html><head><style>",
        "body{font-family:Arial,sans-serif;background:#f4f4f4;padding:20px;color:#333}",
        ".container{max-width:600px;margin:auto;background:#fff;padding:20px;border-radius:8px;"
        "box-shadow:0 0 10px rgba(0,0,0,0.1)}",
        "p{font-size:16px;line-height:1.5;margin:10px 0}",
        "ul,li{font-size:16px;line-height:1.5;margin:10px 0;padding-left:20px}",
        "a{color:#007bff;text-decoration:none}a:hover{text-decoration:underline}",
        "</style></head><body><div class='container'>"
    ]

    for sec in filtered:
        st = sec.type.lower()
        if st == "greeting" and sec.content:
            html_parts.append(f'<p class="greeting">{sec.content}</p>')
        elif st == "paragraph" and sec.content:
            txt = replace_markdown_links(sec.content)
            txt = embed_links(txt, link_map)
            html_parts.append(f"<p>{txt}</p>")
        elif st == "bullet_points" and sec.items:
            html_parts.append("<ul>")
            for itm in sec.items:
                it = replace_markdown_links(itm)
                it = embed_links(it, link_map)
                html_parts.append(f"<li>{it}</li>")
            html_parts.append("</ul>")
        else:
            if sec.content:
                txt = replace_markdown_links(sec.content)
                txt = embed_links(txt, link_map)
                html_parts.append(f"<p>{txt}</p>")

    # 3) Append any leftover links at the bottom
    for anchor, url in link_map.items():
        html_parts.append(f'<p><a href="{url}" target="_blank">{anchor}</a></p>')

    # 4) Closing & signature
    if email.closing:
        html_parts.append(f"<p>{email.closing}</p>")
    if email.signature:
        sig = "\n".join(email.signature) if isinstance(email.signature, list) else email.signature
        html_parts.append(f"<p>{sig.replace(chr(10), '<br>')}</p>")

    html_parts.append("</div></body></html>")
    body = "\n".join(html_parts)

    # 5) Validate structure
    ok, msg = validate_email_structure(body)
    if not ok:
        raise HTTPException(status_code=422, detail=f"Email structure invalid: {msg}")

    return {"subject": email.subject or "", "body": body}
