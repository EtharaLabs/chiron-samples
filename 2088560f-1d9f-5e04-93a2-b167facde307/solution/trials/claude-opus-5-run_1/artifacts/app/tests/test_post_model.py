from api.db import db
from api.models import User, Post
from tests.base_test_case import BaseTestCase


class TestPostModel(BaseTestCase):
    def test_url(self):
        u = User(username='john', email='john@example.com')
        p = Post(text='test post', author=u)
        db.session.add_all([u, p])
        db.session.commit()
        assert p.url == '/api/posts/' + str(p.id)
