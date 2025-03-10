from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from bs4 import BeautifulSoup
import re

app = FastAPI()

# ----------------------------------------------------------------
# Master Email Template (Approved Correct Email)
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
# Validation Function: Checks if the generated email has key elements.
# ----------------------------------------------------------------

def validate_email_structure(html: str, min_paragraphs: int = 3) -> (bool, str):
    soup = BeautifulSoup(html, "html.parser")
    paragraphs = soup.find_all("p")
    
    # Check for greeting: Look for a paragraph starting with "Dear"
    greeting_found = any(p.get_text().strip().startswith("Dear") for p in paragraphs)
    if not greeting_found:
        return False, "Missing greeting."
    
    # Check for minimum paragraphs
    if len(paragraphs) < min_paragraphs:
        return False, "Not enough paragraphs."
    
    # Check for at least one hyperlink
    if not soup.find_all("a"):
        return False, "Missing hyperlink."
    
    # Check for closing phrases
    closing_phrases = ["Cheers", "Best regards", "Sincerely", "Yours truly"]
    closing_found = any(any(phrase in p.get_text() for phrase in closing_phrases) for p in paragraphs)
    if not closing_found:
        return False, "Missing closing."
    
    # Check for signature: Look for a paragraph that either contains <br> tags or a phone number pattern
    signature_found = False
    for p in paragraphs:
        if p.find("br") or re.search(r"\d{3}[-\s]?\d{3}[-\s]?\d{4}", p.get_text()):
            signature_found = True
            break
    if not signature_found:
        return False, "Missing signature."
    
    return True, "Email structure is valid."

# ----------------------------------------------------------------
# Correction Function: Merges missing parts from the master email.
# ----------------------------------------------------------------

def correct_email(generated_html: str, master_html: str) -> str:
    gen_soup = BeautifulSoup(generated_html, "html.parser")
    master_soup = BeautifulSoup(master_html, "html.parser")
    
    container = gen_soup.find("div", class_="container")
    if not container:
        return master_html  # Fallback entirely if container is missing
    
    # Check and insert greeting if missing
    if not any(p.get_text().strip().startswith("Dear") for p in gen_soup.find_all("p")):
        master_greeting = master_soup.find(lambda tag: tag.name == "p" and tag.get_text().strip().startswith("Dear"))
        if master_greeting:
            container.insert(0, master_greeting)
    
    # Check for minimum paragraphs; if missing, append additional ones from master
    paragraphs = gen_soup.find_all("p")
    if len(paragraphs) < 3:
        master_paragraphs = master_soup.find_all("p")
        for p in master_paragraphs[1:]:
            container.append(p)
    
    # Check for hyperlink presence
    if not gen_soup.find_all("a"):
        master_link = master_soup.find("a")
        if master_link:
            container.append(master_link)
    
    # Check for closing and signature
    closing_phrases = ["Cheers", "Best regards", "Sincerely", "Yours truly"]
    if not any(any(phrase in p.get_text() for phrase in closing_phrases) for p in paragraphs):
        master_closing = master_soup.find(lambda tag: tag.name == "p" and any(phrase in tag.get_text() for phrase in closing_phrases))
        if master_closing:
            container.append(master_closing)
    
    signature_found = False
    for p in paragraphs:
        if p.find("br") or re.search(r"\d{3}[-\s]?\d{3}[-\s]?\d{4}", p.get_text()):
            signature_found = True
            break
    if not signature_found:
        master_signature = master_soup.find_all("p")[-1]
        if master_signature:
            container.append(master_signature)
    
    return str(gen_soup)

# ----------------------------------------------------------------
# Models for Dynamic Email Content
# ----------------------------------------------------------------

class EmailSection(BaseModel):
    type: str  # "greeting", "paragraph", "bullet_points", "hyperlinks"
    content: Optional[str] = None   # For text sections like greeting or paragraph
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
        # Validate the email structure
        valid, validation_message = validate_email_structure(html_body)
        if not valid:
            html_body = MASTER_EMAIL_HTML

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
