from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
app = FastAPI()

# Define a model for each section of the email
class EmailSection(BaseModel):
    type: str  # e.g., "greeting", "paragraph", "bullet_points", "hyperlinks"
    content: Optional[str] = None   # For types that require a text value (greeting, paragraph)
    items: Optional[List[str]] = None  # For bullet points or hyperlinks

# Define the payload for the dynamic email formatting endpoint
class DynamicEmailPayload(BaseModel):
    subject: Optional[str] = None
    content: List[EmailSection]
    closing: Optional[str] = None
    signature: Optional[str] = None

@app.post("/format-email-dynamic")
async def format_email_dynamic(email: DynamicEmailPayload):
    """
    Build a styled HTML email using a dynamic, ordered content list.
    Each section in the content array is rendered in order, allowing users
    to decide where each piece (e.g., bullet list, hyperlink) appears.
    For hyperlink sections, each item should be in the format "Display Text|URL".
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
        # Iterate through the ordered content list
        for section in email.content:
            if section.type.lower() == "greeting":
                if section.content:
                    html_body += f"<p>{section.content}</p>\n"
            elif section.type.lower() == "paragraph":
                if section.content:
                    html_body += f"<p>{section.content}</p>\n"
            elif section.type.lower() == "bullet_points":
                if section.items:
                    html_body += "<ul>\n"
                    for item in section.items:
                        html_body += f"  <li>{item}</li>\n"
                    html_body += "</ul>\n"
            elif section.type.lower() == "hyperlinks":
                if section.items:
                    for link in section.items:
                        # Expecting each item as "Display Text|URL"
                        parts = link.split("|")
                        if len(parts) == 2:
                            display_text = parts[0].strip()
                            url = parts[1].strip()
                            html_body += f'<p><a href="{url}" target="_blank">{display_text}</a></p>\n'
                        else:
                            # If not in proper format, just output as paragraph.
                            html_body += f"<p>{link}</p>\n"
            else:
                # For any unrecognized type, default to a paragraph.
                if section.content:
                    html_body += f"<p>{section.content}</p>\n"
        # Append closing and signature if provided
        if email.closing:
            html_body += f"<p>{email.closing}</p>\n"
        if email.signature:
            # Replace newline characters with <br> for multi-line signature formatting.
            formatted_signature = email.signature.replace("\n", "<br>")
            html_body += f"<p>{formatted_signature}</p>\n"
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
    from bs4 import BeautifulSoup
    try:
        soup = BeautifulSoup(payload.html, "html.parser")
        text_content = soup.get_text(separator="\n", strip=True)
        return {"text": text_content}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
