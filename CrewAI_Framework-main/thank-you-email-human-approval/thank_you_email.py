
import os
import re
import ssl
import smtplib
from email.message import EmailMessage

from dotenv import load_dotenv
from crewai import Agent, Task, Crew, Process

load_dotenv()

if not os.getenv("OPENAI_API_KEY"):
    raise ValueError("OPENAI_API_KEY is missing from .env")


# 1. Create the email writer agent
email_writer = Agent(
    role="Thank-You Email Writer",
    goal="Write a professional and personalized thank-you email",
    backstory=(
        "You are an experienced professional communication assistant. "
        "You write clear, polite, and meaningful thank-you emails."
    ),
    verbose=True
)


# 2. Create the email writing task
write_email = Task(
    description=(
        "Write a professional thank-you email to a colleague "
        "who helped with an important project. "
        "Express sincere appreciation for their support, teamwork, "
        "and contribution. Keep the email concise, polite, and warm. "
        "Use placeholders for the colleague's name and sender's name. "
        "Return the email in plain text. Start with a line in this format: "
        "Subject: your subject. Then provide the email body. "
        "Do not include explanations outside the email."
    ),
    expected_output=(
        "A complete thank-you email with a Subject line, greeting, "
        "message, and closing."
    ),
    agent=email_writer,
    human_input=True
)


# 3. Create the Crew
thank_you_crew = Crew(
    agents=[email_writer],
    tasks=[write_email],
    process=Process.sequential,
    verbose=True
)


# 4. Run the Crew and get the email draft
if __name__ == "__main__":
    result = thank_you_crew.kickoff()

    email_draft = getattr(result, "raw", None) or str(result)

    # Extract the subject line
    subject_match = re.search(
        r"(?im)^\s*Subject:\s*(.+?)\s*$",
        email_draft
    )

    if subject_match:
        subject = subject_match.group(1).strip()
        body = email_draft[subject_match.end():].strip()
    else:
        subject = "Thank You for Your Support"
        body = email_draft.strip()

    # Remove common markdown separators if present
    body = body.strip("-").strip()

    print("\n========== EMAIL PREVIEW ==========")
    print(f"To: {os.getenv('RECIPIENT_EMAIL', 'Not configured')}")
    print(f"Subject: {subject}")
    print()
    print(body)
    print("=================================\n")

    # 5. Ask for explicit human approval before sending
    approval = input(
        "Type SEND to approve and send this email, "
        "or press Enter to cancel: "
    ).strip()

    if approval != "SEND":
        print("Email not sent. Human approval was not provided.")
        raise SystemExit

    # 6. Read email configuration
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))

    sender_email = os.getenv("EMAIL_ADDRESS")
    sender_password = os.getenv("EMAIL_PASSWORD")
    recipient_email = os.getenv("RECIPIENT_EMAIL")

    if not sender_email or not sender_password or not recipient_email:
        raise ValueError(
            "Email configuration is missing. "
            "Check EMAIL_ADDRESS, EMAIL_PASSWORD, and RECIPIENT_EMAIL "
            "in your .env file."
        )

    # 7. Prepare the email
    message = EmailMessage()
    message["From"] = sender_email
    message["To"] = recipient_email
    message["Subject"] = subject
    message.set_content(body)

    # 8. Send the email after approval
    try:
        context = ssl.create_default_context()

        with smtplib.SMTP(smtp_host, smtp_port) as server:
            server.starttls(context=context)
            server.login(sender_email, sender_password)
            server.send_message(message)

        print(f"Email successfully sent to {recipient_email}")

    except Exception as error:
        print(f"Failed to send email: {error}")
