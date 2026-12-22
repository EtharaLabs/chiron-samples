"""Email delivery.

The email is handed over to a background thread, so that the request that
triggered it does not have to wait for the mail server.
"""

import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formatdate, make_msgid
from threading import Thread

from jinja2 import Environment, FileSystemLoader, select_autoescape

from api.config import settings

template_env = Environment(
    loader=FileSystemLoader(os.path.join(os.path.dirname(__file__),
                                         'templates')),
    autoescape=select_autoescape(['html', 'htm', 'xml']),
)


def render_template(template, **kwargs):
    return template_env.get_template(template).render(**kwargs)


def _text_part(text, subtype):
    part = MIMEText('', subtype, 'utf-8')
    part.replace_header('Content-Transfer-Encoding', '7bit')
    part.set_payload(text)
    return part


def build_message(sender, to, subject, body, html):
    message = MIMEMultipart()
    alternative = MIMEMultipart('alternative')
    alternative.attach(_text_part(body, 'plain'))
    alternative.attach(_text_part(html, 'html'))
    message.attach(alternative)
    message['Subject'] = subject
    message['From'] = sender
    message['To'] = to
    message['Date'] = formatdate(localtime=True)
    message['Message-ID'] = make_msgid()
    return message


def send_async_email(sender, to, subject, body, html):  # pragma: no cover
    message = build_message(sender, to, subject, body, html)
    server = smtplib.SMTP(settings.MAIL_SERVER, settings.MAIL_PORT)
    try:
        if settings.MAIL_USE_TLS:
            server.starttls()
        if settings.MAIL_USERNAME:
            server.login(settings.MAIL_USERNAME, settings.MAIL_PASSWORD)
        server.send_message(message)
    finally:
        server.quit()


def send_email(to, subject, template, **kwargs):  # pragma: no cover
    body = render_template(template + '.txt', **kwargs)
    html = render_template(template + '.html', **kwargs)
    thread = Thread(target=send_async_email,
                    args=(settings.MAIL_DEFAULT_SENDER, to, subject, body,
                          html))
    thread.start()
    return thread
