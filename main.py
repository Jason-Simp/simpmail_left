from fastapi import FastAPI, HTTPException, Body
from pydantic import BaseModel
from typing import List, Optional
from bs4 import BeautifulSoup
import re

app = FastAPI()

# ----------------------------------------------------------------
# Master Email Template (Fallback if generated email is insufficient)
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
      <p>Dear [Recipient Name],</p>
      <p>Welcome to Brain Bytes Creative, where we turn your ideas into reality.</p>
      <p><a href="https://www.brainbytescreative.com" target="_blank">Visit our website</a></p>
      <p>Best regards,</p>
      <p>Savvy Lorestani<br>CEO, Brain Bytes Creative<br>123-456-7890</p>
    </div>
  </body>
</html>
"""

# ----------------------------------------------------------------
# Utility Functions
# ----------------------------------------------------------------

def count_sentences(html: str) -> int:
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(separator=" ")
    sentences = re.split(r'[.!?]+', text)
    sentences = [s for s in sentences if s.strip()]
    return len(sentences)

def validate_email_structure(html: str, min_sentences: int = 4) -> (bool, str):
    """
    Validate that the generated HTML email has:
      - A greeting (a paragraph starting with "Dear")
      - At least min_sentences overall
      - At least one hyperlink (<a> tag)
      - A closing phrase (e.g., "Cheers", "Best regards", "Sincerely")
      - A signature (detected via <br> tags or phone number)
    """
    soup = BeautifulSoup(html, "html.parser")
    paragraphs = soup.find_all("p")
    
    # Greeting: a paragraph starting with "Dear"
    greeting_found = any(p.get_text().strip().startswith("Dear") for p in paragraphs)
    if not greeting_found:
        return False, "Missing greeting."
    
    # Sentence count
    sentence_count = count_sentences(html)
    if sentence_count < min_sentences:
        return False, f"Not enough sentences (found {sentence_count}, require at least {min_sentences})."
    
    # Hyperlink check
    if not soup.find_all("a"):
        return False, "Missing hyperlink."
    
    # Closing: look for common phrases
    closing_phrases = ["Cheers", "Best regards", "Sincerely", "Yours truly"]
    closing_found = any(any(phrase in p.get_text() for phrase in closing_phrases) for p in paragraphs)
    if not closing_found:
        return False, "Missing closing."
    
    # Signature: look for <br> or phone number
    signature_found = any(p.find("br") or re.search(r"\d{3}[-\s]?\d{3}[-\s]?\d{4}", p.get_text()) for p in paragraphs)
    if not signature_found:
        return False, "Missing signature."
    
    return True, "Email structure is valid."

def parse_plain_text_email(text: str) -> dict:
    """
    Converts a plain text email into a dynamic payload dictionary.
    Assumptions:
      - Lines starting with "Dear" are the greeting.
      - Lines starting with "- " are bullet points.
      - Lines starting with "Hyperlink:" indicate a hyperlink in the format "Hyperlink: Display Text|URL".
      - Lines starting with "Closing:" define the closing.
      - Lines starting with "Signature:" mark the beginning of the signature.
      - All other lines are paragraphs.
    Since there's no subject in your plain text, the subject field remains empty.
    """
    lines = text.splitlines()
    content = []
    closing = None
    signature_lines = []
    subject = ""  # No subject provided
    
    in_signature = False
    for line in lines:
        line = line.strip()
        if not line:
            continue
        # Check for signature marker
        if line.lower().startswith("signature:"):
            in_signature = True
            signature_lines.append(line.split(":", 1)[1].strip())
            continue
        if in_signature:
            signature_lines.append(line)
            continue
        if line.lower().startswith("closing:"):
            closing = line.split(":", 1)[1].strip()
        elif line.lower().startswith("hyperlink:"):
            link_data = line.split(":", 1)[1].strip()
            content.append({"type": "hyperlinks", "items": [link_data]})
        elif line.startswith("- "):
            if content and content[-1]["type"] == "bullet_points":
                content[-1]["items"].append(line[2:].strip())
            else:
                content.append({"type": "bullet_points", "items": [line[2:].strip()]})
        elif line.startswith("Dear"):
            content.append({"type": "greeting", "content": line})
        else:
            content.append({"type": "paragraph", "content": line})
    
    payload = {
        "subject": subject,
        "content": content,
        "closing": closing,
        "signature": "\n".join(signature_lines) if signature_lines else None
    }
    return payload

# ----------------------------------------------------------------
# Models for Dynamic Email Content (JSON Endpoint)
# ----------------------------------------------------------------

class EmailSection(BaseModel):
    type: str  # e.g., "greeting", "paragraph", "bullet_points", "hyperlinks"
    content: Optional[str] = None
    items: Optional[List[str]] = None

class DynamicEmailPayload(BaseModel):
    subject: Optional[str] = None
    content: List[EmailSection]
    closing: Optional[str] = None
    signature: Optional[str] = None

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
                html_body += f"<p>{section.content}</p>\n"
            elif stype == "paragraph" and section.content:
                html_body += f"<p>{section.content}</p>\n"
            elif stype == "bullet_points" and section.items:
                html_body += "<ul>\n"
                for item in section.items:
                    html_body += f"  <li>{item}</li>\n"
                html_body += "</ul>\n"
            elif stype == "hyperlinks" and section.items:
                for link in section.items:
                    parts = link.split("|")
                    if len(parts) == 2:
                        display_text = parts[0].strip()
                        url = parts[1].strip()
                        if display_text and url:
                            html_body += f'<p><a href="{url}" target="_blank">{display_text}</a></p>\n'
                    else:
                        html_body += f"<p>{link}</p>\n"
            else:
                if section.content:
                    html_body += f"<p>{section.content}</p>\n"
        if email.closing:
            html_body += f"<p>{email.closing}</p>\n"
        if email.signature:
            formatted_signature = email.signature.replace("\n", "<br>")
            html_body += f"<p>{formatted_signature}</p>\n"
        html_body += """
    </div>
  </body>
</html>
"""
        valid, msg = validate_email_structure(html_body)
        if not valid:
            html_body = MASTER_EMAIL_HTML
        return {"subject": email.subject or "", "body": html_body}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ----------------------------------------------------------------
# Plain Text Email Formatting Endpoint
# ----------------------------------------------------------------

@app.post("/format-email-plaintext")
async def format_email_plaintext(email_text: str = Body(..., media_type="text/plain")):
    """
    Accepts a plain text email, converts it into a dynamic payload using our parser,
    and then formats it as a styled HTML email using the same logic as the dynamic endpoint.
    """
    try:
        # Convert plain text to structured payload (dict)
        payload = parse_plain_text_email(email_text)
        # Build the HTML email using similar logic as in the JSON endpoint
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
                html_body += f"<p>{section['content']}</p>\n"
            elif stype == "paragraph" and section.get("content"):
                html_body += f"<p>{section['content']}</p>\n"
            elif stype == "bullet_points" and section.get("items"):
                html_body += "<ul>\n"
                for item in section["items"]:
                    html_body += f"  <li>{item}</li>\n"
                html_body += "</ul>\n"
            elif stype == "hyperlinks" and section.get("items"):
                for link in section["items"]:
                    parts = link.split("|")
                    if len(parts) == 2:
                        display_text = parts[0].strip()
                        url = parts[1].strip()
                        if display_text and url:
                            html_body += f'<p><a href="{url}" target="_blank">{display_text}</a></p>\n'
                    else:
                        html_body += f"<p>{link}</p>\n"
            else:
                if section.get("content"):
                    html_body += f"<p>{section['content']}</p>\n"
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
        valid, msg = validate_email_structure(html_body)
        if not valid:
            html_body = MASTER_EMAIL_HTML
        return {"subject": payload.get("subject", ""), "body": html_body}
    except Exception as e:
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
        raise HTTPException(status_code=500, detail=str(e))
