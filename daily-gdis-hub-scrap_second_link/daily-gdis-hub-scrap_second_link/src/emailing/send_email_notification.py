import smtplib
import ssl
from email.message import EmailMessage
import mimetypes
import yaml
import os
from emailing.render_template import render_email_template
from pathlib import Path
from dotenv import load_dotenv
import logging

logger = logging.getLogger(__name__)

load_dotenv()


# Original Code: Gabriel Gellner, https://gitlab.k8s.cloud.statcan.ca/srmd/sdmx/sdmx-pipeline/statsend/


def attach_file_to_email(email, filepath, filename):
    """Attach a file identified by filename, to an email message
    Source: https://techoverflow.net/2021/03/23/how-to-send-email-with-file-attachment-via-smtp-in-python/"""

    with open(filepath, "rb") as fp:
        file_data = fp.read()
        maintype, _, subtype = (
            mimetypes.guess_type(filename)[0] or "application/octet-stream"
        ).partition("/")
        email.add_attachment(
            file_data, maintype=maintype, subtype=subtype, filename=filename
        )


def send_mail_smtp(yamlpath: str):
    """Send an email using SMTP with the specifications provided in a YAML file.

    Args:
        yamlpath (str): The path to the YAML file containing email specifications.

    Raises:
        ValueError: If the YAML file is invalid or missing required fields.
    """

    # Read Yaml spec
    with Path(yamlpath).open("r") as f:
        spec = yaml.safe_load(f)

    # Get metadata dictionary
    if "metadata" in spec:
        metadata = spec["metadata"]
    else:
        raise ValueError("No email metadata provided in YAML.")

    # Convert attachment path to filename
    file_name = os.path.basename(metadata["attachment"])

    # Prepare email message
    email_message = EmailMessage()
    email_message["Subject"] = metadata["subject"]
    email_message["From"] = metadata["sender"]
    email_message["To"] = ", ".join(metadata["recipient"])

    # Prepare body of message
    email_body = render_email_template(
        template_name="email_template.jinja",
        client_name=metadata["client_name"],
        project=metadata["project_name"],
        file_name=file_name,
        developer_contact_email=metadata["developer_contact_email"],
        dissemination_email=metadata["dissemination_email"],
    )
    email_message.set_content(email_body)
    """
    if metadata["attachment"] != "":
        attach_file_to_email(
            email_message, metadata["attachment"], filename=file_name
        )  # consider timestamping filename on email
    """    
    # Ensure SMTP credentials are set
    SMTP_USER = os.getenv("SMTP_USER")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
    if not SMTP_USER or not SMTP_PASSWORD:
        raise ValueError(
            "SMTP_USER and SMTP_PASSWORD must be set in environment variables."
        )

    # Log into server
    smtp_server = "email-smtp.ca-central-1.amazonaws.com"
    context = ssl.create_default_context()  # DeprecationWarning: ssl.PROTOCOL_TLS is deprecated for context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    try:
        with smtplib.SMTP(smtp_server, 587, timeout=30) as server:
            server.set_debuglevel(1)
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
            server.login(SMTP_USER, SMTP_PASSWORD)
            # Sending mail
            server.sendmail(
                metadata["sender"],
                metadata["recipient"],
                email_message.as_string(),
            )

    except smtplib.SMTPServerDisconnected as e:
        logger.warning("SMTP Server disconnected")
        




if __name__ == "__main__":
    # send_mail_smtp(yamlpath="tests/job.yaml")
    pass
