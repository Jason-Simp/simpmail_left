from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List
from bs4 import BeautifulSoup

app = FastAPI()

# -------------------------------
# Models for Complex Email Payload
# -------------------------------

class ServiceItem(BaseModel):
    title: str
    details: str

class Services(BaseModel):
    description: str
    items: List[ServiceItem]

class BodyContent(BaseModel):
    introduction: str
    overview: str
    services: Services
    conclusion: str
    callToAction: str

class Signature(BaseModel):
    name: str
    phone: str
    title: str

class ComplexEmailPayload(BaseModel):
    to: str
    greeting: str
    body: BodyContent
    closing: str
    signature: Signature
    website: str

# -------------------------------
# Email Formatting Endpoint
# -------------------------------

@app.post("/format-email")
async def format_email(email: ComplexEmailPayload):
    try:
        html_body = f"""
<html>
  <head>
    <style>
      body {{
        font-family: Arial, sans-serif;
        background-color: #f4f4f4;
        padding: 20px;
        color: #333;
      }}
      .container {{
        max-width: 600px;
        margin: auto;
        background: #fff;
        padding: 20px;
        border-radius: 8px;
        box-shadow: 0 0 10px rgba(0,0,0,0.1);
      }}
      p {{
        font-size: 16px;
        line-height: 1.5;
        margin: 10px 0;
      }}
      ul {{
        padding-left: 20px;
        margin: 10px 0;
      }}
      li {{
        margin-bottom: 5px;
      }}
      a {{
        color: #007bff;
        text-decoration: none;
      }}
      a:hover {{
        text-decoration: underline;
      }}
    </style>
  </head>
  <body>
    <div class="container">
      <p>{email.greeting}</p>
      <p>{email.body.introduction}</p>
      <p>{email.body.overview}</p>
      <p><strong>{email.body.services.description}</strong></p>
      <ul>
"""
        for item in email.body.services.items:
            html_body += f"        <li><strong>{item.title}</strong>: {item.details}</li>\n"
        html_body += f"""      </ul>
      <p>{email.body.conclusion}</p>
      <p>{email.body.callToAction}</p>
      <p>{email.closing}</p>
      <p><strong>{email.signature.name}</strong> - {email.signature.title} - {email.signature.phone}</p>
      <p><a href="{email.website}" target="_blank">Visit our website</a></p>
    </div>
  </body>
</html>
"""
        return {"subject": email.to, "body": html_body}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# -------------------------------
# HTML-to-Text Endpoint
# -------------------------------

class HTMLPayload(BaseModel):
    html: str

@app.post("/html-to-text")
async def html_to_text_endpoint(payload: HTMLPayload):
    try:
        soup = BeautifulSoup(payload.html, "html.parser")
        # Using separator="\n" to preserve line breaks
        text_content = soup.get_text(separator="\n", strip=True)
        return {"text": text_content}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
