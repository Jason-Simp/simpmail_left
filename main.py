# main.py

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Union
from bs4 import BeautifulSoup
import re, unicodedata

app = FastAPI()

# ────────────────────────────────────────────────────────────────────────────────
# Regex Patterns
# ────────────────────────────────────────────────────────────────────────────────

MD_LINK_RE  = re.compile(r'\[(.*?)\]\((https?://[^\s)]+)\)')
BARE_URL_RE = re.compile(r'(?<!["\'>])\b(https?://[^\s<]+)\b')
SENT_SPLIT  = re.compile(r'[\.!?]+')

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

def replace_links(text: str) -> str:
    text = MD_LINK_RE.sub(r'<a href="\2" target="_blank">\1</a>', text)
    return BARE_URL_RE.sub(r'<a href="\1" target="_blank">\1</a>', text)

def count_sentences(html: str) -> int:
    raw = BeautifulSoup(html, "html.parser").get_text(" ")
    return sum(1 for part in SENT_SPLIT.split(raw) if part.strip())

def starts_with_emoji(s: str) -> bool:
    if not s: return False
    cat = unicodedata.category(s[0])
    return cat.startswith("So") or cat.startswith("Sk")

def starts_with_number(s: str) -> bool:
    return bool(re.match(r'^\s*\d+\.', s))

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
        "sincerely","best regards","kind regards","warm regards","regards",
        "best wishes","all the best","thank you","thanks again","many thanks",
        "with appreciation","appreciatively","respectfully","respectfully yours",
        "yours truly","cheers","take care","looking forward to your response",
        "thanks for your time","have a great day"
    }
    idx = None
    for i,p in enumerate(paras):
        t = p.get_text().strip().lower()
        if any(t==f"{c}," or t==f"{c}!" for c in closings):
            idx = i
            break
    if idx is None:
        return False, "Missing approved closing."
    if len(paras) <= idx+1:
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
    signature: Optional[Union[str,List[str]]] = None

# ────────────────────────────────────────────────────────────────────────────────
# Endpoint
# ────────────────────────────────────────────────────────────────────────────────

@app.post("/format-email-dynamic")
async def format_email_dynamic(data: Payload):
    # extract any pipe-links
    link_map = {}
    sections = []
    for sec in data.content:
        if sec.type.lower() in ("web_link","web_links") and sec.items:
            for itm in sec.items:
                if "|" in itm:
                    a,u = itm.split("|",1)
                    link_map[a.strip()] = u.strip()
        else:
            sections.append(sec)

    html = [f"<html><head><style>{CSS}</style></head><body><div class='container'>"]

    for sec in sections:
        t = sec.type.lower()

        # greeting
        if t=="greeting" and sec.content:
            html.append(f'<p class="greeting">{sec.content}</p>')

        # paragraph
        elif t=="paragraph" and sec.content:
            p = replace_links(sec.content)
            for a,u in list(link_map.items()):
                p,count = re.subn(re.escape(a), f'<a href="{u}" target="_blank">{a}</a>', p,1)
                if count: del link_map[a]
            html.append(f"<p>{p}</p>")

        # bullet_points (only if items exist and none start with emoji or number)
        elif t=="bullet_points" and sec.items:
            if any(starts_with_emoji(i) or starts_with_number(i) for i in sec.items):
                # treat each as paragraph
                for itm in sec.items:
                    p = replace_links(itm)
                    for a,u in list(link_map.items()):
                        p,c = re.subn(re.escape(a), f'<a href="{u}" target="_blank">{a}</a>', p,1)
                        if c: del link_map[a]
                    html.append(f"<p>{p}</p>")
            else:
                html.append("<ul>")
                for itm in sec.items:
                    p = replace_links(itm)
                    for a,u in list(link_map.items()):
                        p,c = re.subn(re.escape(a), f'<a href="{u}" target="_blank">{a}</a>', p,1)
                        if c: del link_map[a]
                    html.append(f"<li>{p}</li>")
                html.append("</ul>")

        # fallback
        else:
            if sec.content:
                p = replace_links(sec.content)
                for a,u in list(link_map.items()):
                    p,c = re.subn(re.escape(a), f'<a href="{u}" target="_blank">{a}</a>', p,1)
                    if c: del link_map[a]
                html.append(f"<p>{p}</p>")

    # leftover pipe-links
    for a,u in link_map.items():
        html.append(f'<p><a href="{u}" target="_blank">{a}</a></p>')

    # closing & signature
    if data.closing:
        html.append(f"<p>{data.closing}</p>")
    if data.signature:
        sig = "\n".join(data.signature) if isinstance(data.signature,list) else data.signature
        html.append(f"<p>{sig.replace(chr(10),'<br>')}</p>")

    html.append("</div></body></html>")
    body = "\n".join(html)

    ok,msg = validate(body)
    if not ok:
        raise HTTPException(status_code=422, detail=f"Invalid email: {msg}")

    return {"subject": data.subject or "", "body": body}
