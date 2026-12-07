import time

from app.logging_config import log_json


def send_welcome_email(email: str, name: str):
    time.sleep(1)  # pretend to talk to an email server
    log_json(event="welcome_email_sent", to=email, name=name)