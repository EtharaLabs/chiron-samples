"""Fake data generation, run as ``python -m api.fake users N`` or
``python -m api.fake posts N``."""

import random

import click
from faker import Faker

from api.db import db
from api.models import User, Post

faker = Faker()


@click.group()
def fake():
    """Fake data commands."""
    db.init()


@fake.command()
@click.argument('num', type=int)
def users(num):  # pragma: no cover
    """Create the given number of fake users."""
    session = db.session
    users = []
    for i in range(num):
        user = User(username=faker.user_name(), email=faker.email(),
                    about_me=faker.sentence())
        session.add(user)
        users.append(user)

    # create some followers as well
    for user in users:
        num_followers = random.randint(0, 5)
        for i in range(num_followers):
            following = random.choice(users)
            if user != following:
                user.follow(following)

    session.commit()
    print(num, 'users added.')


@fake.command()
@click.argument('num', type=int)
def posts(num):  # pragma: no cover
    """Create the given number of fake posts, assigned to random users."""
    session = db.session
    users = session.scalars(User.select()).all()
    for i in range(num):
        user = random.choice(users)
        post = Post(text=faker.paragraph(), author=user,
                    timestamp=faker.date_time_this_year())
        session.add(post)
    session.commit()
    print(num, 'posts added.')


if __name__ == '__main__':
    fake()
