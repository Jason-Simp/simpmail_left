# main.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Union
from bs4 import BeautifulSoup
import re

app = FastAPI()


# ────────────────────────────────────────────────────────────────────────────────
# Helpers: Markdown link replacement, inline embedding, sentence counting, validation
# ────────────────────────────────────────────────────────────────────────────────

def replace_markdown_links(text: str) -> str:
    # 1) Markdown-style: [Text](URL)
    text = re.sub(
        r'\[(.*?)\]\((https?://[^\s)]+)\)',
        r'<a href="\2" target="_blank">\1</a>',
        text
    )
    # 2) Auto-link bare URLs
    text = re.sub(
        r'(?<!["\'>])\b(https?://[^\s<]+)\b',
        r'<a href="\1" target="_blank">\1</a>',
        text
    )
    return text

def embed_links(text: str, link_map: dict) -> str:
    """
    Replace the first occurrence of each anchor in text with its <a> tag,
    then remove it from link_map.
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

    # 1) Greeting: must have <p class="greeting">
    if not soup.find("p", class_="greeting"):
        return False, "Missing greeting."

    # 2) Minimum sentence count
    if count_sentences(html) < min_sentences:
        return False, "Not enough sentences."

    # 3) At least one link
    if not soup.find("a"):
        return False, "Missing web link."

    # 4) Closing must match approved list
    approved_closings = [
        "sincerely,",
        "best regards,",
        "kind regards,",
        "warm regards,",
        "regards,",
        "best wishes,",
        "all the best,",
        "thank you,",
        "thanks again,",
        "many thanks,",
        "with appreciation,",
        "appreciatively,",
        "respectfully,",
        "respectfully yours,",
        "yours truly,",
        "cheers,",
        "take care,",
        "looking forward to your response,",
        "thanks for your time,",
        "have a great day,"
    ]
    close_idxs = [
        i for i, p in enumerate(paragraphs)
        if p.get_text().strip().lower() in approved_closings
    ]
    if not close_idxs:
        return False, "Missing or unapproved closing."

    # 5) Signature: there must be at least one <p> after the last closing
    last_close = close_idxs[-1]
    if len(paragraphs) <= last_close + 1:
        return False, "Missing signature."

    return True, "OK"


# ────────────────────────────────────────────────────────────────────────────────
# Models
# ────────────────────────────────────────────────────────────────────────────────

class EmailSection(BaseModel):
    type: str                      # "greeting", "paragraph", "bullet_points", "web_link", etc.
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
    # 1) Extract web_link(s) into link_map
    link_map = {}
    filtered = []
    for sec in email.content:
        t = sec.type.lower()
        if t in ("web_link", "web_links") and sec.items:
            for item in sec.items:
                # We don't enforce exact-match; just store anchor|url pairs if present
                if "|" in item:
                    anchor, url = item.split("|", 1)
                    link_map[anchor.strip()] = url.strip()
                else:
                    # Also run Markdown conversion inline for any leftover text
                    # We'll append that later if no pipe was used
                    link_map[item] = None
        else:
            filtered.append(sec)

    # 2) Build HTML
    parts = [
        "<html><head><style>",
        "body{font-family:Arial,sans-serif;background:#f4f4f4;padding:20px;color:#333}",
        ".container{max-width:600px;margin:auto;background:#fff;padding:20px;"
        "border-radius:8px;box-shadow:0 0 10px rgba(0,0,0,0.1)}",
        "p{font-size:16px;line-height:1.5;margin:10px 0}",
        "ul,li{font-size:16px;line-height:1.5;margin:10px 0;padding-left:20px}",
        "a{color:#007bff;text-decoration:none}a:hover{text-decoration:underline}",
        "</style></head><body><div class='container'>"
    ]

    for sec in filtered:
        st = sec.type.lower()

        if st == "greeting" and sec.content:
            parts.append(f'<p class="greeting">{sec.content}</p>')

        elif st == "paragraph" and sec.content:
            text = replace_markdown_links(sec.content)
            text = embed_links(text, link_map)
            parts.append(f"<p>{text}</p>")

        elif st == "bullet_points" and sec.items:
            parts.append("<ul>")
            for itm in sec.items:
                it = replace_markdown_links(itm)
                it = embed_links(it, link_map)
                parts.append(f"<li>{it}</li>")
            parts.append("</ul>")

        elif st in ("web_link", "web_links") and sec.items:
            # Render any standalone web_link items
            for item in sec.items:
                # Convert any Markdown link in the string
                rendered = replace_markdown_links(item)
                rendered = embed_links(rendered, link_map)
                parts.append(f"<p>{rendered}</p>")

        else:
            if sec.content:
                text = replace_markdown_links(sec.content)
                text = embed_links(text, link_map)
                parts.append(f"<p>{text}</p>")

    # 3) Append leftover pipe-defined links
    for anchor, url in link_map.items():
        if url:
            parts.append(f'<p><a href="{url}" target="_blank">{anchor}</a></p>')

    # 4) Closing & signature
    if email.closing:
        parts.append(f"<p>{email.closing}</p>")
    if email.signature:
        sig = "\n".join(email.signature) if isinstance(email.signature, list) else email.signature
        parts.append(f"<p>{sig.replace(chr(10),'<br>')}</p>")

    parts.append("</div></body></html>")
    body = "\n".join(parts)

    # 5) Validate and return
    ok, msg = validate_email_structure(body)
    if not ok:
        raise HTTPException(status_code=422, detail=f"Email structure invalid: {msg}")

    return {"subject": email.subject or "", "body": body}
