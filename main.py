# main.py

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Union
from bs4 import BeautifulSoup
import re

app = FastAPI()

# ────────────────────────────────────────────────────────────────────────────────
# Regex Patterns
# ────────────────────────────────────────────────────────────────────────────────

MD_LINK_RE   = re.compile(r'\[(.*?)\]\((https?://[^\s)]+)\)')
BARE_URL_RE  = re.compile(r'(?<!["\'>])\b(https?://[^\s<]+)\b')
SENT_SPLIT   = re.compile(r'[\.!?]+')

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

def replace_md_links(text: str) -> str:
    text = MD_LINK_RE.sub(r'<a href="\2" target="_blank">\1</a>', text)
    return BARE_URL_RE.sub(r'<a href="\1" target="_blank">\1</a>', text)

def count_sentences(html: str) -> int:
    raw = BeautifulSoup(html, "html.parser").get_text(" ")
    return sum(1 for part in SENT_SPLIT.split(raw) if part.strip())

def validate(html: str) -> (bool, str):
    soup = BeautifulSoup(html, "html.parser")
    paras = soup.find_all("p")

    if not soup.find("p", class_="greeting"):
        return False, "Missing greeting."
    if count_sentences(html) < 2:
        return False, "Too few sentences."
    if not soup.find("a"):
        return False, "Missing a link."
    closings = {
        "sincerely", "best regards", "kind regards", "warm regards",
        "regards", "best wishes", "all the best", "thank you",
        "thanks again", "many thanks", "with appreciation",
        "appreciatively", "respectfully", "respectfully yours",
        "yours truly", "cheers", "take care",
        "looking forward to your response", "thanks for your time",
        "have a great day"
    }
    idx = None
    for i, p in enumerate(paras):
        t = p.get_text().strip().lower()
        if any(t == f"{c}," or t == f"{c}!" for c in closings):
            idx = i
            break
    if idx is None:
        return False, "Missing approved closing."
    if len(paras) <= idx + 1:
        return False, "Missing signature."
    return True, "OK"

# ────────────────────────────────────────────────────────────────────────────────
# Models
# ────────────────────────────────────────────────────────────────────────────────

class Section(BaseModel):
    type: str
    content: Optional[str] = None
    items: Optional[List[str]] = None

class Payload(BaseModel):
    subject: Optional[str] = None
    content: List[Section]
    closing: Optional[str] = None
    signature: Optional[Union[str, List[str]]] = None

# ────────────────────────────────────────────────────────────────────────────────
# Endpoint
# ────────────────────────────────────────────────────────────────────────────────

@app.post("/format-email-dynamic")
async def format_email_dynamic(data: Payload):
    # collect pipe‐links
    links = {}
    filtered = []
    for sec in data.content:
        t = sec.type.lower()
        if t in ("web_link", "web_links") and sec.items:
            for itm in sec.items:
                if "|" in itm:
                    a, u = itm.split("|", 1)
                    links[a.strip()] = u.strip()
        else:
            filtered.append(sec)

    html = [f"<html><head><style>{CSS}</style></head><body><div class='container'>"]

    for sec in filtered:
        st = sec.type.lower()
        if st == "greeting" and sec.content:
            html.append(f'<p class="greeting">{sec.content}</p>')

        elif st == "paragraph" and sec.content:
            txt = replace_md_links(sec.content)
            for a,u in list(links.items()):
                txt, cnt = re.subn(re.escape(a), f'<a href="{u}" target="_blank">{a}</a>', txt, count=1)
                if cnt: del links[a]
            html.append(f"<p>{txt}</p>")

        elif st == "bullet_points" and sec.items:
            html.append("<ul>")
            for itm in sec.items:
                it = replace_md_links(itm)
                for a,u in list(links.items()):
                    it, cnt = re.subn(re.escape(a), f'<a href="{u}" target="_blank">{a}</a>', it, count=1)
                    if cnt: del links[a]
                html.append(f"<li>{it}</li>")
            html.append("</ul>")

        else:
            if sec.content:
                txt = replace_md_links(sec.content)
                for a,u in list(links.items()):
                    txt, cnt = re.subn(re.escape(a), f'<a href="{u}" target="_blank">{a}</a>', txt, count=1)
                    if cnt: del links[a]
                html.append(f"<p>{txt}</p>")

    # leftovers
    for a,u in links.items():
        html.append(f'<p><a href="{u}" target="_blank">{a}</a></p>')

    # closing & signature
    if data.closing:
        html.append(f"<p>{data.closing}</p>")
    if data.signature:
        sig = ("\n".join(data.signature)
               if isinstance(data.signature, list) else data.signature)
        html.append(f"<p>{sig.replace(chr(10),'<br>')}</p>")

    html.append("</div></body></html>")
    body = "\n".join(html)

    ok,msg = validate(body)
    if not ok:
        raise HTTPException(status_code=422, detail=f"Invalid: {msg}")

    return {"subject": data.subject or "", "body": body}
