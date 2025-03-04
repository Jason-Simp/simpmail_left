from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from bs4 import BeautifulSoup

app = FastAPI()

# ----------------------------------------------------------------
# Flexible Email Payload Model: All parts are optional for maximum flexibility.
# ----------------------------------------------------------------

class FlexibleEmailPayload(BaseModel):
    subject: Optional[str] = None        # Optional email subject (can be used as a title)
    greeting: Optional[str] = None         # E.g., "Dear Andrew,"
    paragraphs: Optional[List[str]] = None # A list of paragraphs (free text) that will be each wrapped in <p> tags
    bullet_points: Optional[List[str]] = None  # Optional list of bullet points for lists
    closing: Optional[str] = None          # Optional closing remarks (e.g., "Best regards,")
    signature: Optional[str] = None        # Optional signature text (e.g., "Savvy Lorestani - CEO, Brain Bytes Creative - 123-456-7890")
    website: Optional[str] = None          # Optional website URL (the hyperlink will be labeled "Visit our website")

# ----------------------------------------------------------------
# Flexible Email Formatting Endpoint
# ----------------------------------------------------------------

@app.post("/format-email-flex")
async def format_email_flexible(email: FlexibleEmailPayload):
    try:
        # Start building the HTML with inline CSS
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
      ul {
        padding-left: 20px;
        margin: 10px 0;
      }
      li {
        margin-bottom: 5px;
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

        # Add signature if provided
        if email.signature:
            html_body += f"<p>{email.signature}</p>\n"

        # Add website hyperlink if provided
        if email.website:
            html_body += f'<p><a href="{email.website}" target="_blank">Visit our website</a></p>\n'

        # Finish the HTML document
        html_body += """
    </div>
  </body>
</html>
"""
        # Return the result as a JSON with subject and body (HTML)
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
    try:
        soup = BeautifulSoup(payload.html, "html.parser")
        # Use a newline as a separator to preserve paragraph breaks
        text_content = soup.get_text(separator="\n", strip=True)
        return {"text": text_content}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
