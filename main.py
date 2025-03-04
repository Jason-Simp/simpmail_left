from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from bs4 import BeautifulSoup

app = FastAPI()

# ----------------------------------------------------------------
# Models for the Flexible Email Payload
# ----------------------------------------------------------------

class Hyperlink(BaseModel):
    text: str   # Display text for the link (e.g., "Click for Details")
    url: str    # Actual URL (e.g., "https://cezoom.com")

class FlexibleEmailPayload(BaseModel):
    subject: Optional[str] = None         # Optional subject line
    greeting: Optional[str] = None          # e.g., "Dear Andrew,"
    paragraphs: Optional[List[str]] = None  # List of paragraphs to wrap in <p> tags
    bullet_points: Optional[List[str]] = None  # List of bullet points for an unordered list
    closing: Optional[str] = None           # e.g., "Best regards,"
    signature: Optional[str] = None         # Signature text; "\n" will be converted to <br>
    # Instead of a single website, we now allow multiple hyperlinks
    hyperlinks: Optional[List[Hyperlink]] = None  

    class Config:
        extra = 'allow'  # Allow additional fields (if needed)

# ----------------------------------------------------------------
# Flexible Email Formatting Endpoint
# ----------------------------------------------------------------

@app.post("/format-email-flex")
async def format_email_flexible(email: FlexibleEmailPayload):
    """
    Builds a styled HTML email from a flexible payload.
    This includes optional paragraphs, bullet points, and hyperlinks.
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
        # Add greeting if provided
        if email.greeting:
            html_body += f"<p>{email.greeting}</p>\n"

        # Add paragraphs
        if email.paragraphs:
            for para in email.paragraphs:
                html_body += f"<p>{para}</p>\n"

        # Add bullet points as a list
        if email.bullet_points:
            html_body += "<ul>\n"
            for point in email.bullet_points:
                html_body += f"  <li>{point}</li>\n"
            html_body += "</ul>\n"

        # Add closing if provided
        if email.closing:
            html_body += f"<p>{email.closing}</p>\n"

        # Add signature if provided (convert newlines to <br>)
        if email.signature:
            formatted_signature = email.signature.replace("\n", "<br>")
            html_body += f"<p>{formatted_signature}</p>\n"

        # Add hyperlinks if provided
        if email.hyperlinks:
            for link in email.hyperlinks:
                html_body += f'<p><a href="{link.url}" target="_blank">{link.text}</a></p>\n'

        html_body += """
    </div>
  </body>
</html>
"""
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
    """
    Converts HTML content to plain text using BeautifulSoup.
    """
    try:
        soup = BeautifulSoup(payload.html, "html.parser")
        text_content = soup.get_text(separator="\n", strip=True)
        return {"text": text_content}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
