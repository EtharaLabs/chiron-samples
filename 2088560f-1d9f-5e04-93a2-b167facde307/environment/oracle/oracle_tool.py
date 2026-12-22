"""Helpers that run the original microblog-api through its own code.

    python oracle_tool.py create-db   create an empty database at DATABASE_URL
                                      from the original models
    python oracle_tool.py seed        add the demo users, posts and follows to
                                      the database at DATABASE_URL

Both commands import the original application from ORACLE_APP (default
/opt/oracle/app) and touch the database only through the methods the original
models provide: Model.select(), db.session.add() and db.session.scalar().
"""
import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.environ.get('ORACLE_APP', '/opt/oracle/app'))

DEMO_PASSWORD = 'password'
DEMO_USERS = [
    ('alice', 'alice@example.com', 'Alice writes about birds.'),
    ('bob', 'bob@example.com', None),
    ('carol', 'carol@example.com', 'Carol posts photos.'),
    ('dave', 'dave@example.com', None),
    ('erin', 'erin@example.com', 'Erin reviews books.'),
]
DEMO_FOLLOWS = [('alice', 'bob'), ('alice', 'carol'), ('bob', 'alice'),
                ('carol', 'erin'), ('dave', 'alice'), ('erin', 'alice')]
DEMO_START = datetime(2024, 6, 1, 9, 0, 0)


def app_context():
    if not os.environ.get('DATABASE_URL'):
        sys.exit('DATABASE_URL is not set')
    from api.app import create_app
    app = create_app()
    context = app.app_context()
    context.push()
    return app


def create_db():
    app_context()
    from api.app import db
    db.create_all()


def seed():
    app_context()
    from api.app import db
    from api.models import User, Post

    users = {}
    for username, email, about_me in DEMO_USERS:
        user = db.session.scalar(User.select().where(
            User.username == username))
        if user is None:
            user = User(username=username, email=email, about_me=about_me,
                        password=DEMO_PASSWORD)
            db.session.add(user)
        users[username] = user
    db.session.commit()

    stamp = DEMO_START
    for round_number in range(1, 5):
        for username, _, _ in DEMO_USERS:
            stamp += timedelta(minutes=7)
            db.session.add(Post(
                text=f'Post {round_number} by {username}',
                author=users[username], timestamp=stamp))
    db.session.commit()

    for follower, followed in DEMO_FOLLOWS:
        users[follower].follow(users[followed])
    db.session.commit()
    print(f'seeded {len(DEMO_USERS)} users (password "{DEMO_PASSWORD}"), '
          f'{4 * len(DEMO_USERS)} posts and {len(DEMO_FOLLOWS)} follows')


if __name__ == '__main__':
    commands = {'create-db': create_db, 'seed': seed}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        sys.exit(__doc__)
    commands[sys.argv[1]]()
