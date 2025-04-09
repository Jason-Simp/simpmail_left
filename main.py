from fastapi import FastAPI, HTTPException, Body
from pydantic import BaseModel
from typing import List, Optional, Union
from bs4 import BeautifulSoup
import re
import traceback

app = FastAPI()

# ----------------------------------------------------------------
# Master Email Template (Reference - not used as fallback now)
# ----------------------------------------------------------------

MASTER_EMAIL_HTML = """
<html>
  <head>
    <style>
      body {
        font-family: Arial, sans-serif;
        background-color: #f4f4f4;
        padding: 20px;
        color: #333;
      }
      .container {
        max-width: 600px;
        margin: auto;
        background: #fff;
        padding: 20px;
        border-radius: 8px;
        box-shadow: 0 0 10px rgba(0,0,0,0.1);
      }
      p {
        font-size: 16px;
        line-height: 1.5;
        margin: 10px 0;
      }
      a {
        color: #007bff;
        text-decoration: none;
      }
      a:hover {
        text-decoration: underline;
      }
    </style>
  </head>
  <body>
    <div class="container">
      <p class="greeting">Dear [Recipient Name],</p>
      <p>Welcome to Brain Bytes Creative, where we turn your ideas into reality.</p>
      <p><a href="https://www.brainbytescreative.com" target="_blank">Visit our website</a></p>
      <p>Best regards,</p>
      <p>Savvy Lorestani<br>CEO, Brain Bytes Creative<br>123-456-7890</p>
    </div>
  </body>
</html>
"""

# ----------------------------------------------------------------
# Helper function: Replace Markdown-style links with HTML <a> tags
# ----------------------------------------------------------------

def replace_markdown_links(text: str) -> str:
    """
    This function replaces Markdown-style link syntax [Text](URL)
    with an HTML <a> tag that opens the link in a new tab.
    """
    # The regex matches: [any text](any URL)
    return re.sub(r'\[(.*?)\]\((.*?)\)', r'<a href="\2" target="_blank">\1</a>', text)

# ----------------------------------------------------------------
# Utility Functions for Validation
# ----------------------------------------------------------------

def count_sentences(html: str) -> int:
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(separator=" ")
    sentences = re.split(r'[.!?]+', text)
    sentences = [s for s in sentences if s.strip()]
    return len(sentences)

def validate_email_structure(html: str, min_sentences: int = 2) -> (bool, str):
    """
    Validates that the generated HTML email has:
      - A greeting (<p> element with class "greeting")
      - At least min_sentences overall (here set to 2)
      - At least one web link (<a> tag)
      - A closing phrase (e.g., "Cheers", "Best regards", etc.)
      - A signature (detected via <br> tags or a phone number pattern)
    """
    soup = BeautifulSoup(html, "html.parser")
    paragraphs = soup.find_all("p")
    
    # Check for greeting using element with class "greeting"
    greeting_found = bool(soup.find("p", class_="greeting"))
    if not greeting_found:
        return False, "Missing greeting."
    
    # Check for minimum sentence count
    sentence_count = count_sentences(html)
    if sentence_count < min_sentences:
        return False, f"Not enough sentences (found {sentence_count}, require at least {min_sentences})."
    
    # Check for at least one web link (<a> tag)
    if not soup.find_all("a"):
        return False, "Missing web link."
    
    # Check for closing phrases
    closing_phrases = ["cheers", "best regards", "sincerely", "yours truly", "regards"]
    closing_found = any(any(phrase in p.get_text().lower() for phrase in closing_phrases) for p in paragraphs)
    if not closing_found:
        return False, "Missing closing."
    
    # Check for signature (detect <br> tags or phone number)
    signature_found = any(p.find("br") or re.search(r"\d{3}[-\s]?\d{3}[-\s]?\d{4}", p.get_text()) for p in paragraphs)
    if not signature_found:
        return False, "Missing signature."
    
    return True, "Email structure is valid."

# ----------------------------------------------------------------
# Models for Dynamic Email Content (JSON Endpoint)
# ----------------------------------------------------------------

class EmailSection(BaseModel):
    type: str  # e.g., "greeting", "paragraph", "bullet_points", "web_link", or "web_links"
    content: Optional[str] = None
    items: Optional[List[str]] = None

class DynamicEmailPayload(BaseModel):
    subject: Optional[str] = None
    content: List[EmailSection]
    closing: Optional[str] = None
    signature: Optional[Union[str, List[str]]] = None

# ----------------------------------------------------------------
# Dynamic Email Formatting Endpoint (JSON)
# ----------------------------------------------------------------

@app.post("/format-email-dynamic")
async def format_email_dynamic(email: DynamicEmailPayload):
    try:
        html_body = """
<html>
  <head>
    <style>
      body {
        font-family: Arial, sans-serif;
        background-color: #f4f4f4;
        padding: 20px;
        color: #333;
      }
      .container {
        max-width: 600px;
        margin: auto;
        background: #fff;
        padding: 20px;
        border-radius: 8px;
        box-shadow: 0 0 10px rgba(0,0,0,0.1);
      }
      p {
        font-size: 16px;
        line-height: 1.5;
        margin: 10px 0;
      }
      ul, li {
        font-size: 16px;
        line-height: 1.5;
        margin: 10px 0;
        padding-left: 20px;
      }
      a {
        color: #007bff;
        text-decoration: none;
      }
      a:hover {
        text-decoration: underline;
      }
    </style>
  </head>
  <body>
    <div class="container">
"""
        for section in email.content:
            stype = section.type.lower()
            if stype == "greeting" and section.content:
                # For greeting, add a CSS class "greeting"
                html_body += f'<p class="greeting">{section.content}</p>\n'
            elif stype == "paragraph" and section.content:
                # Replace any Markdown links in paragraph content
                processed_text = replace_markdown_links(section.content)
                html_body += f"<p>{processed_text}</p>\n"
            elif stype == "bullet_points" and section.items:
                html_body += "<ul>\n"
                for item in section.items:
                    # Process bullet points for inline Markdown links as well
                    processed_item = replace_markdown_links(item)
                    html_body += f"  <li>{processed_item}</li>\n"
                html_body += "</ul>\n"
            elif stype in ["web_link", "web_links"] and section.items:
                for link in section.items:
                    # First, check for Markdown link syntax: [Text](URL)
                    md_match = re.match(r'^\[(.*?)\]\((.*?)\)$', link)
                    if md_match:
                        display_text = md_match.group(1).strip()
                        url = md_match.group(2).strip()
                        if display_text and url:
                            html_body += f'<p><a href="{url}" target="_blank">{display_text}</a></p>\n'
                        continue
                    # Otherwise, assume pipe-delimited format "Text|URL"
                    parts = link.split("|")
                    if len(parts) == 2:
                        display_text = parts[0].strip()
                        url = parts[1].strip()
                        if display_text and url:
                            html_body += f'<p><a href="{url}" target="_blank">{display_text}</a></p>\n'
                    else:
                        continue
            else:
                if section.content:
                    processed_text = replace_markdown_links(section.content)
                    html_body += f"<p>{processed_text}</p>\n"
        if email.closing:
            html_body += f"<p>{email.closing}</p>\n"
        if email.signature:
            if isinstance(email.signature, list):
                signature_str = "\n".join(email.signature)
            else:
                signature_str = email.signature
            formatted_signature = signature_str.replace("\n", "<br>")
            html_body += f"<p>{formatted_signature}</p>\n"
        html_body += """
    </div>
  </body>
</html>
"""
        valid, msg = validate_email_structure(html_body, min_sentences=2)
        if not valid:
            raise HTTPException(status_code=422, detail=f"Email structure invalid: {msg}")
        return {"subject": email.subject or "", "body": html_body}
    except Exception as e:
        tb = traceback.format_exc()
        print("Error in /format-email-dynamic:")
        print(tb)
        raise HTTPException(status_code=500, detail=str(e))

# ----------------------------------------------------------------
# Plain Text Email Formatting Endpoint
# ----------------------------------------------------------------

def parse_plain_text_email(text: str) -> dict:
    """
    Converts a plain text email into a structured payload dictionary.
    Heuristics:
      - The first line starting with "Dear" is considered the greeting.
      - Lines starting with "- " are bullet points.
      - Lines containing "http" or "www." are considered web links (Markdown-style or pipe-delimited).
      - Lines containing common closing words indicate the closing; subsequent lines are part of the signature.
      - All other lines are treated as paragraphs.
    """
    lines = text.splitlines()
    content = []
    closing = None
    signature_lines = []
    subject = ""
    in_signature = False
    hyperlink_found = False
    closing_words = ["cheers", "best regards", "sincerely", "regards", "yours truly"]

    for line in lines:
        line = line.strip()
        if not line:
            continue

        if not content and line.lower().startswith("dear"):
            content.append({"type": "greeting", "content": line})
            continue

        if any(word in line.lower() for word in closing_words):
            closing = line
            in_signature = True
            continue

        if in_signature:
            signature_lines.append(line)
            continue

        if line.startswith("- "):
            if content and content[-1]["type"] == "bullet_points":
                content[-1]["items"].append(line[2:].strip())
            else:
                content.append({"type": "bullet_points", "items": [line[2:].strip()]})
            continue

        if not hyperlink_found and ("http" in line or "www." in line):
            md_match = re.match(r'^\[(.*?)\]\((.*?)\)$', line)
            if md_match:
                link_item = line  # Already Markdown-style.
            else:
                link_item = f"Click Here|{line}"
            content.append({"type": "web_link", "items": [link_item]})
            hyperlink_found = True
            continue

        content.append({"type": "paragraph", "content": line})

    payload = {
        "subject": subject,
        "content": content,
        "closing": closing,
        "signature": "\n".join(signature_lines) if signature_lines else None
    }
    return payload

@app.post("/format-email-plaintext")
async def format_email_plaintext(email_text: str = Body(..., media_type="text/plain")):
    try:
        payload = parse_plain_text_email(email_text)
        html_body = """
<html>
  <head>
    <style>
      body {
        font-family: Arial, sans-serif;
        background-color: #f4f4f4;
        padding: 20px;
        color: #333;
      }
      .container {
        max-width: 600px;
        margin: auto;
        background: #fff;
        padding: 20px;
        border-radius: 8px;
        box-shadow: 0 0 10px rgba(0,0,0,0.1);
      }
      p {
        font-size: 16px;
        line-height: 1.5;
        margin: 10px 0;
      }
      ul, li {
        font-size: 16px;
        line-height: 1.5;
        margin: 10px 0;
        padding-left: 20px;
      }
      a {
        color: #007bff;
        text-decoration: none;
      }
      a:hover {
        text-decoration: underline;
      }
    </style>
  </head>
  <body>
    <div class="container">
"""
        for section in payload["content"]:
            stype = section["type"].lower()
            if stype == "greeting" and section.get("content"):
                html_body += f'<p class="greeting">{section["content"]}</p>\n'
            elif stype == "paragraph" and section.get("content"):
                processed_text = replace_markdown_links(section["content"])
                html_body += f"<p>{processed_text}</p>\n"
            elif stype == "bullet_points" and section.get("items"):
                html_body += "<ul>\n"
                for item in section["items"]:
                    processed_item = replace_markdown_links(item)
                    html_body += f"  <li>{processed_item}</li>\n"
                html_body += "</ul>\n"
            elif stype in ["web_link", "web_links"] and section.get("items"):
                for link in section["items"]:
                    md_match = re.match(r'^\[(.*?)\]\((.*?)\)$', link)
                    if md_match:
                        display_text = md_match.group(1).strip()
                        url = md_match.group(2).strip()
                        if display_text and url:
                            html_body += f'<p><a href="{url}" target="_blank">{display_text}</a></p>\n'
                        continue
                    parts = link.split("|")
                    if len(parts) == 2:
                        display_text = parts[0].strip()
                        url = parts[1].strip()
                        if display_text and url:
                            html_body += f'<p><a href="{url}" target="_blank">{display_text}</a></p>\n'
                    else:
                        continue
            else:
                if section.get("content"):
                    processed_text = replace_markdown_links(section["content"])
                    html_body += f"<p>{processed_text}</p>\n"
        if payload.get("closing"):
            html_body += f"<p>{payload['closing']}</p>\n"
        if payload.get("signature"):
            formatted_signature = payload["signature"].replace("\n", "<br>")
            html_body += f"<p>{formatted_signature}</p>\n"
        html_body += """
    </div>
  </body>
</html>
"""
        valid, msg = validate_email_structure(html_body, min_sentences=2)
        if not valid:
            raise HTTPException(status_code=422, detail=f"Email structure invalid: {msg}")
        return {"subject": payload.get("subject", ""), "body": html_body}
    except Exception as e:
        tb = traceback.format_exc()
        print("Error in /format-email-plaintext:")
        print(tb)
        raise HTTPException(status_code=500, detail=str(e))

# ----------------------------------------------------------------
# HTML-to-Text Endpoint (Utility)
# ----------------------------------------------------------------

class HTMLPayload(BaseModel):
    html: str

@app.post("/html-to-text")
async def html_to_text_endpoint(payload: HTMLPayload):
    from bs4 import BeautifulSoup
    try:
        soup = BeautifulSoup(payload.html, "html.parser")
        text_content = soup.get_text(separator="\n", strip=True)
        return {"text": text_content}
    except Exception as e:
        tb = traceback.format_exc()
        print("Error in /html-to-text:")
        print(tb)
        raise HTTPException(status_code=500, detail=str(e))
