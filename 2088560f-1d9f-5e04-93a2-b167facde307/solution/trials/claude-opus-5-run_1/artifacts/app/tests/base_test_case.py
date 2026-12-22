from fastapi.testclient import TestClient

from api.app import create_app
from api.config import Config
from api.db import db
from api.models import User


class TestConfig(Config):
    TESTING = True
    DISABLE_AUTH = True
    DATABASE_URL = 'sqlite://'


class TestConfigWithAuth(TestConfig):
    DISABLE_AUTH = False
    REFRESH_TOKEN_IN_BODY = True
    OAUTH2_PROVIDERS = {
        'foo': {
            'client_id': 'foo-id',
            'client_secret': 'foo-secret',
            'authorize_url': 'https://foo.com/login',
            'access_token_url': 'https://foo.com/token',
            'get_user': {
                'url': 'https://foo.com/me',
                'email': lambda json: json['email'],
            },
            'scopes': ['user', 'email'],
        },
    }
    OAUTH2_REDIRECT_URI = 'http://localhost/oauth2/{provider}/callback'


class BaseTestCase:
    config = TestConfig

    def setup_method(self):
        # a copy of the configuration, so that a test that changes a setting
        # does not affect the other tests
        self.app_config = type('AppConfig', (self.config,), {})
        self.app = create_app(self.app_config)
        db.create_all()
        user = User(username='test', email='test@example.com', password='foo')
        db.session.add(user)
        db.session.commit()
        # the cookie that carries the refresh token is a secure cookie, so
        # the client has to talk to the application over https for it to be
        # returned with the following requests
        self.client = TestClient(self.app, base_url='https://localhost:5000',
                                 follow_redirects=False)

    def teardown_method(self):
        db.session.close()
        db.drop_all()
        db.remove_session()
