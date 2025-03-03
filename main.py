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
        # Build an HTML string using the detailed payload data
        html_body = f"""
        <html>
          <body>
            <p>{email.greeting}</p>
            <p>{email.body.introduction}</p>
            <p>{email.body.overview}</p>
            <p>{email.body.services.description}</p>
            <ul>
        """
        for item in email.body.services.items:
            html_body += f"<li><b>{item.title}</b>: {item.details}</li>"
        html_body += f"""
            </ul>
            <p>{email.body.conclusion}</p>
            <p>{email.body.callToAction}</p>
            <p>{email.closing}</p>
            <p>{email.signature.name} - {email.signature.title} - {email.signature.phone}</p>
            <p>Visit our website: <a href="{email.website}" target="_blank">{email.website}</a></p>
          </body>
        </html>
        """
        # Here we return the "to" field as the subject; adjust if needed
        return {"subject": email.to, "body": html_body}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
