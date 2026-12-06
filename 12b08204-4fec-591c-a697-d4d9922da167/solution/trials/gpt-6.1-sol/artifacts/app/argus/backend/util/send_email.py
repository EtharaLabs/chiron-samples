from fastapi import Request
from argus.backend.util.config import Config
import logging
import smtplib
from io import BytesIO
from typing import List, Set, TypedDict
from smtplib import SMTPException
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
from email.mime.text import MIMEText

class Attachment(TypedDict):
    filename: str
    data: BytesIO

class Email:
    """
    Responsible for sending emails
    """
    _attachments_size_limit = 10485760
    _body_size_limit = 26214400

    def __init__(self, init_connection=True, *, request: Request=None):
        self.sender: str = ''
        self._password: str = ''
        self._user: str = ''
        self._server_host: str = ''
        self._server_port: int = 0
        self._connection: smtplib.SMTP | None = None
        if init_connection:
            self._connect(request=request)

    def _retrieve_credentials(self):
        self.sender = Config.load_yaml_config()['EMAIL_SENDER']
        self._password = Config.load_yaml_config()['EMAIL_SENDER_PASS']
        self._user = Config.load_yaml_config()['EMAIL_SENDER_USER']
        self._server_host = Config.load_yaml_config()['EMAIL_SERVER']
        self._server_port = int(Config.load_yaml_config()['EMAIL_SERVER_PORT'])

    def _connect(self, *, request: Request=None):
        self._retrieve_credentials()
        try:
            self._connection = smtplib.SMTP(host=self._server_host, port=self._server_port)
            self._connection.ehlo()
            self._connection.starttls()
            self._connection.login(user=self._user, password=self._password)
        except SMTPException as details:
            logging.getLogger(__name__).error('Failed to initialize smtp session %s', details)

    def _is_connection_open(self):
        if not self._connection:
            return False
        try:
            status, _ = self._connection.noop()
        except SMTPException:
            status = -1
        return True if status == 250 else False

    def _prepare_email(self, subject: str, content: str, recipients: List[str], html: bool=True, attachments: list[Attachment]=None):
        msg = MIMEMultipart()
        msg['subject'] = subject
        msg['from'] = self.sender
        assert recipients, 'No recipients provided'
        msg['to'] = ','.join(recipients)
        if html:
            text_part = MIMEText(content, 'html')
        else:
            text_part = MIMEText(content, 'plain')
        for attachment in attachments or []:
            p = MIMEApplication(attachment['data'].read(), Name=attachment['filename'])
            attachment['data'].close()
            p['Content-Disposition'] = f"attachment; filename={attachment['filename']}"
            msg.attach(p)
        msg.attach(text_part)
        email = msg.as_string()
        return email

    def send(self, subject, content, recipients, html=True, attachments: list[Attachment]=None, *, request: Request=None):
        """
        :param subject: text
        :param content: text/html
        :param recipients: iterable, list of recipients
        :param html: True/False
        :param files: paths of the files that will be attached to the email
        :return:
        """
        email = self._prepare_email(subject, content, recipients, html, attachments)
        self._send_email(recipients, email)

    def _send_email(self, recipients, email, *, request: Request=None):
        if not self._is_connection_open():
            self._connect(request=request)
        self._connection.sendmail(self.sender, recipients, email)

    def __del__(self):
        if self._connection:
            self._connection.quit()
