from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from bs4 import BeautifulSoup

app = FastAPI()

# Define the data model for the incoming email content
class EmailContent(BaseModel):
    subject: str
    body: str

def format_email_body(html_body: str) -> str:
    # Parse the HTML using BeautifulSoup
    soup = BeautifulSoup(html_body, 'html.parser')
    
    # 1. Ensure all hyperlinks open in a new tab
    for link in soup.find_all('a'):
        link['target'] = '_blank'
    
    # 2. Format headings (h1, h2, h3)
    for heading in soup.find_all(['h1', 'h2', 'h3']):
        if heading.name == 'h1':
            heading['style'] = 'font-size: 24px; color: #333; font-weight: bold; margin-bottom: 10px;'
        elif heading.name == 'h2':
            heading['style'] = 'font-size: 20px; color: #333; font-weight: bold; margin-bottom: 8px;'
        elif heading.name == 'h3':
            heading['style'] = 'font-size: 18px; color: #333; font-weight: bold; margin-bottom: 6px;'
    
    # 3. Standardize paragraph styling
    for p in soup.find_all('p'):
        p['style'] = 'font-size: 16px; color: #555; line-height: 1.5; margin: 10px 0;'
    
    # 4. Format lists (unordered and ordered)
    for ul in soup.find_all('ul'):
        ul['style'] = 'padding-left: 20px; margin: 10px 0; list-style-type: disc;'
    for ol in soup.find_all('ol'):
        ol['style'] = 'padding-left: 20px; margin: 10px 0; list-style-type: decimal;'
    for li in soup.find_all('li'):
        li['style'] = 'margin-bottom: 5px;'
    
    # 5. Format images for responsiveness
    for img in soup.find_all('img'):
        img['style'] = 'max-width: 100%; height: auto; display: block; margin: auto;'
    
    # 6. Optional: Format buttons (anchor tags with a specific class, e.g., "button")
    for btn in soup.find_all('a', class_='button'):
        btn['style'] = ('display: inline-block; padding: 12px 24px; font-size: 18px; '
                        'color: #ffffff; background-color: #007bff; text-decoration: none; '
                        'border-radius: 5px;')
    
    # Return the modified HTML as a string
    return str(soup)

@app.post("/format-email")
async def format_email(email: EmailContent):
    try:
        formatted_body = format_email_body(email.body)
        return {"subject": email.subject, "body": formatted_body}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
