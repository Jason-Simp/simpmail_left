from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI()

# Define a new Pydantic model for the updated email format
class NewEmailPayload(BaseModel):
    recipient: str            # e.g., "Andrew"
    website: str              # e.g., "https://www.brainbytescreative.com/"
    signature_name: str       # e.g., "Savvy Lorestani"
    signature_title: str      # e.g., "CEO, Brain Bytes Creative"
    signature_phone: str      # e.g., "123-456-7890"

@app.post("/format-email")
async def format_email(email: NewEmailPayload):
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
                box-shadow: 0 0 10px rgba(0, 0, 0, 0.1);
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
              <p>Dear {email.recipient},</p>
              <p>We're thrilled to welcome you to Brain Bytes Creative, your trusted ally in turning ambitious ideas into striking realities! At BBC, we excel in offering customized approaches that uplift brands and produce outstanding results.</p>
              <p>Our expertise covers a wide spectrum, ensuring that no matter your business stage—whether a budding startup seeking a unique identity or an established firm revamping its marketing strategy—we’re here to assist. Here’s a glimpse into our services:</p>
              <ul>
                <li><strong>Brand Development</strong>: Designing a memorable brand identity that hits home with your audience.</li>
                <li><strong>Digital Marketing</strong>: Creating smart strategies to boost your online visibility and client interaction.</li>
                <li><strong>Creative Design</strong>: Crafting captivating visuals that grab attention and effectively deliver your message.</li>
                <li><strong>Content Creation</strong>: Producing engaging content that narrates your story and resonates with your audience.</li>
              </ul>
              <p>Our team of industry specialists partners closely with clients, ensuring that our work not only aligns with their vision but also exceeds their unique expectations. We take pride in our unwavering focus on quality, creativity, and impactful results.</p>
              <p>Eager to move forward? Visit our <strong><a href="{email.website}" target="_blank">website</a></strong> to see how we can collaborate and unlock the full potential of your brand. We eagerly await the opportunity to empower your business to new heights!</p>
              <p>Best regards,</p>
              <p>{email.signature_name}<br>
                 {email.signature_title}<br>
                 {email.signature_phone}</p>
            </div>
          </body>
        </html>
        """
        # Here we use the recipient's name as the subject for simplicity.
        return {"subject": email.recipient, "body": html_body}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
