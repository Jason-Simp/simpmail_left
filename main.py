from fastapi import FastAPI, HTTPException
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
# Utility Functions for Validation
# ----------------------------------------------------------------

def count_sentences(html: str) -> int:
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(separator=" ")
    sentences = re.split(r'[.!?]+', text)
    sentences = [s for s in sentences if s.strip()]
    return len(sentences)

def validate_email_structure(html: str, min_sentences: int = 4) -> (bool, str):
    """
    Validates that the generated HTML email has:
      - A greeting (a paragraph starting with "Dear")
      - At least min_sentences in total
      - At least one hyperlink (<a> tag)
      - A closing phrase (e.g., "Cheers", "Best regards", "Sincerely")
      - A signature (detected via <br> tags or a phone number pattern)
    """
    soup = BeautifulSoup(html, "html.parser")
    paragraphs = soup.find_all("p")
    
    # Greeting check: Look for a paragraph starting with "Dear"
    greeting_found = any(p.get_text().strip().startswith("Dear") for p in paragraphs)
    if not greeting_found:
        return False, "Missing greeting."
    
    # Check for minimum sentences in the entire text
    sentence_count = count_sentences(html)
    if sentence_count < min_sentences:
        return False, f"Not enough sentences (found {sentence_count}, require at least {min_sentences})."
    
    # Check for at least one hyperlink
    if not soup.find_all("a"):
        return False, "Missing hyperlink."
    
    # Check for closing: look for common closing phrases
    closing_phrases = ["Cheers", "Best regards", "Sincerely", "Yours truly"]
    closing_found = any(any(phrase in p.get_text() for phrase in closing_phrases) for p in paragraphs)
    if not closing_found:
        return False, "Missing closing."
    
    # Check for signature: look for <br> tags or a phone number
    signature_found = any(p.find("br") or re.search(r"\d{3}[-\s]?\d{3}[-\s]?\d{4}", p.get_text()) for p in paragraphs)
    if not signature_found:
        return False, "Missing signature."
    
    return True, "Email structure is valid."

# ----------------------------------------------------------------
# Models for Dynamic Email Content
# ----------------------------------------------------------------

class EmailSection(BaseModel):
    type: str  # e.g., "greeting", "paragraph", "bullet_points", "hyperlinks"
    content: Optional[str] = None   # For text sections like greeting, paragraph
    items: Optional[List[str]] = None  # For bullet lists or hyperlink lists

class DynamicEmailPayload(BaseModel):
    subject: Optional[str] = None
    content: List[EmailSection]
    closing: Optional[str] = None
    signature: Optional[str] = None

# ----------------------------------------------------------------
# Dynamic Email Formatting Endpoint
# ----------------------------------------------------------------

@app.post("/format-email-dynamic")
async def format_email_dynamic(email: DynamicEmailPayload):
    """
    Builds a styled HTML email from an ordered list of content sections.
    Users define each section with a type (e.g., greeting, paragraph, bullet_points, hyperlinks).
    For hyperlinks, each item should be in the format "Display Text|URL".
    If the generated email doesn't meet validation criteria, it falls back to the master template.
    """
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
        # Process each section in the ordered content list
        for section in email.content:
            section_type = section.type.lower()
            if section_type == "greeting" and section.content:
                html_body += f"<p>{section.content}</p>\n"
            elif section_type == "paragraph" and section.content:
                html_body += f"<p>{section.content}</p>\n"
            elif section_type == "bullet_points" and section.items:
                html_body += "<ul>\n"
                for item in section.items:
                    html_body += f"  <li>{item}</li>\n"
                html_body += "</ul>\n"
            elif section_type == "hyperlinks" and section.items:
                for link in section.items:
                    parts = link.split("|")
                    if len(parts) == 2:
                        display_text = parts[0].strip()
                        url = parts[1].strip()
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
        # Validate the generated email structure
        valid, validation_message = validate_email_structure(html_body)
        if not valid:
            # Fallback to master template if validation fails
            html_body = MASTER_EMAIL_HTML
        return {"subject": email.subject or "", "body": html_body}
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
