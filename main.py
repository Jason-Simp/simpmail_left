from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List

app = FastAPI()

# Define models to match your complex payload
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

@app.post("/format-email")
async def format_email(email: ComplexEmailPayload):
    try:
        # Build an HTML string with inline CSS for styling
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
                background: #ffffff;
                padding: 20px;
                border-radius: 8px;
                box-shadow: 0px 0px 10px rgba(0, 0, 0, 0.1);
              }}
              h1, h2, h3 {{
                color: #333;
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
            html_body += f"<li><strong>{item.title}</strong>: {item.details}</li>"
        html_body += f"""
              </ul>
              <p>{email.body.conclusion}</p>
              <p>{email.body.callToAction}</p>
              <p>{email.closing}</p>
              <p><strong>{email.signature.name}</strong> - {email.signature.title} - {email.signature.phone}</p>
              <p>Visit our website: <a href="{email.website}" target="_blank">{email.website}</a></p>
            </div>
          </body>
        </html>
        """
        return {"subject": email.to, "body": html_body}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
