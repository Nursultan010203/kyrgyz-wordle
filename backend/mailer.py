"""Отправка писем через SMTP. Настройки в .env, см. AUTH_SETUP.md."""
import logging
import os
import smtplib
import ssl
from email.message import EmailMessage

logger = logging.getLogger(__name__)


def is_configured() -> bool:
    if os.getenv("SMTP_USER") and not os.getenv("SMTP_PASSWORD"):
        # Настройка не закончена: письма всё равно не уйдут
        return False
    return bool(os.getenv("SMTP_HOST") and os.getenv("MAIL_FROM"))


def public_url() -> str:
    """Адрес сайта для игрока: на него ведут письма и возвращают Google/Apple."""
    return os.getenv("PUBLIC_URL", "http://localhost:5173").rstrip("/")


def send_mail(to: str, subject: str, text: str) -> None:
    host = os.environ["SMTP_HOST"]
    port = int(os.getenv("SMTP_PORT") or 587)
    user = os.getenv("SMTP_USER")

    message = EmailMessage()
    message["From"] = os.environ["MAIL_FROM"]
    message["To"] = to
    message["Subject"] = subject
    message.set_content(text)

    context = ssl.create_default_context()
    if port == 465:
        smtp = smtplib.SMTP_SSL(host, port, timeout=20, context=context)
    else:
        smtp = smtplib.SMTP(host, port, timeout=20)
    with smtp:
        if port != 465:
            smtp.ehlo()
            # Пароль от почты никогда не уходит без шифрования
            if user or smtp.has_extn("starttls"):
                smtp.starttls(context=context)
        if user:
            smtp.login(user, os.getenv("SMTP_PASSWORD") or "")
        smtp.send_message(message)


def send_mail_quietly(to: str, subject: str, text: str) -> None:
    """Для фоновых задач: ошибка почты не должна ронять ответ игроку."""
    try:
        send_mail(to, subject, text)
    except (OSError, smtplib.SMTPException):
        logger.exception("Could not send an email")
