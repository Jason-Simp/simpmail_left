from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from bs4 import BeautifulSoup
import re

app = FastAPI()

# ----------------------------------------------------------------
# Models for Dynamic Email Content
# ----------------------------------------------------------------

class EmailSection(BaseModel):
    type: str  # e.g., "greeting", "paragraph", "bullet_points", "hyperlinks"
    content: Optional[str] = None   # For text sections (greeting, paragraph)
    items: Optional[List[str]] = None  # For bullet points or hyperlinks

class DynamicEmailPayload(BaseModel):
    subject: Optional[str] = None
    content: List[EmailSection]
    closing: Optional[str] = None
    signature: Optional[str] = None

# ----------------------------------------------------------------
# Validation Function: Check for key elements in the generated email HTML
# ----------------------------------------------------------------

def validate_email_structure(html: str, min_paragraphs: int = 3) -> (bool, str):
    """
    Checks that the HTML email has:
      - At least one <p> that starts with "Dear" (greeting)
      - At least min_paragraphs <p> elements overall
      - At least one hyperlink (<a> tag)
      - At least one <p> that contains a common closing phrase
      - At least one <p> that appears to be a multi-line signature (or contains a phone number)
    """
    soup = BeautifulSoup(html, "html.parser")
    paragraphs = soup.find_all("p")
    
    # Check greeting: look for a <p> that starts with "Dear"
    greeting_found = any(p.get_text().strip().startswith("Dear") for p in paragraphs)
    if not greeting_found:
        return False, "Missing greeting."
    
    # Check for enough paragraphs
    if len(paragraphs) < min_paragraphs:
        return False, "Not enough paragraphs."
    
    # Check for hyperlink presence
    if not soup.find_all("a"):
        return False, "Missing hyperlink."
    
    # Check for closing: common phrases
    closing_phrases = ["Cheers", "Best regards", "Sincerely", "Yours truly"]
    closing_found = any(any(phrase in p.get_text() for phrase in closing_phrases) for p in paragraphs)
    if not closing_found:
        return False, "Missing closing."
    
    # Check for signature: look for a <p> that either contains <br> tags or a phone number pattern
    signature_found = False
    for p in paragraphs:
        text = p.get_text()
        if p.find("br") or re.search(r"\d{3}[-\s]?\d{3}[-\s]?\d{4}", text):
            signature_found = True
            break
    if not signature_found:
        return False, "Missing signature."
    
    return True, "Email structure is valid."

# Pre-approved fallback email template
approved_email_template = """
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
# Dynamic Email Formatting Endpoint
# ----------------------------------------------------------------

@app.post("/format-email-dynamic")
async def format_email_dynamic(email: DynamicEmailPayload):
    """
    Builds a styled HTML email from a dynamic, ordered content list.
    Users specify the order via a list of content sections, where each section 
    can be of type "greeting", "paragraph", "bullet_points", or "hyperlinks".
    For hyperlinks, each item should be in the format "Display Text|URL".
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
        # Process each content section in order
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
                # Unrecognized section type defaults to paragraph
                if section.content:
                    html_body += f"<p>{section.content}</p>\n"
        # Append closing and signature if provided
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
            # If the email is not valid, use the approved template as fallback.
            html_body = approved_email_template

        return {"subject": email.subject or "", "body": html_body}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ----------------------------------------------------------------
# HTML-to-Text Endpoint (Optional Utility)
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
