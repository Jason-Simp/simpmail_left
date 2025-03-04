from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from bs4 import BeautifulSoup

app = FastAPI()

# ----------------------------------------------------------------
# Flexible Email Payload Model (allows extra fields)
# ----------------------------------------------------------------

class FlexibleEmailPayload(BaseModel):
    subject: Optional[str] = None         # Optional subject line
    greeting: Optional[str] = None        # e.g., "Dear Andrew,"
    paragraphs: Optional[List[str]] = None    # List of paragraphs for the email body
    bullet_points: Optional[List[str]] = None # List of bullet points to create a list
    closing: Optional[str] = None             # e.g., "Best regards,"
    signature: Optional[str] = None           # Signature text (can contain "\n" for line breaks)
    website: Optional[str] = None             # Plain URL (e.g., "https://www.brainbytescreative.com")

    class Config:
        extra = 'allow'  # Allow extra keys from integrations (e.g., Monday.com)

# ----------------------------------------------------------------
# Flexible Email Formatting Endpoint
# ----------------------------------------------------------------

@app.post("/format-email-flex")
async def format_email_flexible(email: FlexibleEmailPayload):
    try:
        # Determine the URL to use for the hyperlink.
        # If 'website' is provided, use it; otherwise, look through extra keys.
        website_url = email.website
        if not website_url:
            # Look through all keys not defined in our model
            for key, value in email.__dict__.items():
                if key not in {"subject", "greeting", "paragraphs", "bullet_points", "closing", "signature", "website"}:
                    if isinstance(value, str) and value.startswith("http"):
                        website_url = value
                        break

        # Start building the HTML email with inline CSS for styling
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

        # Add each paragraph (if provided)
        if email.paragraphs:
            for para in email.paragraphs:
                html_body += f"<p>{para}</p>\n"

        # Add bullet points as an unordered list if provided
        if email.bullet_points:
            html_body += "<ul>\n"
            for point in email.bullet_points:
                html_body += f"  <li>{point}</li>\n"
            html_body += "</ul>\n"

        # Add closing if provided
        if email.closing:
            html_body += f"<p>{email.closing}</p>\n"

        # Add signature if provided.
        # Convert newline characters to <br> tags for multi-line signature formatting.
        if email.signature:
            formatted_signature = email.signature.replace("\n", "<br>")
            html_body += f"<p>{formatted_signature}</p>\n"

        # Add website hyperlink if a URL is determined
        if website_url:
            html_body += f'<p><a href="{website_url}" target="_blank">Visit our website</a></p>\n'

        # Finish the HTML document
        html_body += """
    </div>
  </body>
</html>
"""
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
    """
    Converts HTML content to plain text using BeautifulSoup.
    """
    try:
        soup = BeautifulSoup(payload.html, "html.parser")
        text_content = soup.get_text(separator="\n", strip=True)
        return {"text": text_content}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
