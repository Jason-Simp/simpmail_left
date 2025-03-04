from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from bs4 import BeautifulSoup

app = FastAPI()

# ----------------------------------------------------------------
# Flexible Email Payload Model
# ----------------------------------------------------------------

class FlexibleEmailPayload(BaseModel):
    subject: Optional[str] = None         # Optional subject
    greeting: Optional[str] = None        # e.g., "Dear Andrew,"
    paragraphs: Optional[List[str]] = None    # e.g., ["Welcome to BBC...", "We can help your business grow..."]
    bullet_points: Optional[List[str]] = None # e.g., ["Custom Design Solutions", "Digital Marketing", ...]
    closing: Optional[str] = None             # e.g., "Best regards,"
    signature: Optional[str] = None           # e.g., "Savvy Lorestani - CEO, Brain Bytes Creative - 123-456-7890"
    website: Optional[str] = None             # Plain URL only (e.g., "https://www.brainbytescreative.com")

# ----------------------------------------------------------------
# Flexible Email Formatting Endpoint
# ----------------------------------------------------------------

@app.post("/format-email-flex")
async def format_email_flexible(email: FlexibleEmailPayload):
    """
    Builds a styled HTML email from a flexible payload.
    All fields are optional except for the user's preference.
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

        # Greeting
        if email.greeting:
            html_body += f"<p>{email.greeting}</p>\n"

        # Paragraphs
        if email.paragraphs:
            for para in email.paragraphs:
                html_body += f"<p>{para}</p>\n"

        # Bullet points
        if email.bullet_points:
            html_body += "<ul>\n"
            for point in email.bullet_points:
                html_body += f"  <li>{point}</li>\n"
            html_body += "</ul>\n"

        # Closing
        if email.closing:
            html_body += f"<p>{email.closing}</p>\n"

        # Signature
        if email.signature:
            html_body += f"<p>{email.signature}</p>\n"

        # Website Link (assuming plain URL is given)
        if email.website:
            html_body += f'<p><a href="{email.website}" target="_blank">Visit our website</a></p>\n'

        # Finish HTML
        html_body += """
    </div>
  </body>
</html>
"""

        return {"subject": email.subject or "", "body": html_body}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ----------------------------------------------------------------
# HTML-to-Text Endpoint
# ----------------------------------------------------------------

class HTMLPayload(BaseModel):
    html: str

@app.post("/html-to-text")
async def html_to_text_endpoint(payload: HTMLPayload):
    """
    Converts HTML content to plain text using BeautifulSoup.
    """
    try:
        soup = BeautifulSoup(payload.html, "html.parser")
        # Use a newline separator to preserve paragraphs
        text_content = soup.get_text(separator="\n", strip=True)
        return {"text": text_content}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
