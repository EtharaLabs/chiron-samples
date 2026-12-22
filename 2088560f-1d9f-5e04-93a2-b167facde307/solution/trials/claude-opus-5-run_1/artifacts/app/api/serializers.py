"""Conversion of the database models into the JSON documents that the API
returns."""


def dump_datetime(value):
    return value.isoformat() + 'Z'


def dump_user(user):
    return {
        'id': user.id,
        'url': user.url,
        'username': user.username,
        'email': user.email,
        'has_password': user.has_password,
        'avatar_url': user.avatar_url,
        'about_me': user.about_me,
        'first_seen': dump_datetime(user.first_seen),
        'last_seen': dump_datetime(user.last_seen),
        'posts_url': user.posts_url,
    }


def dump_post(post):
    return {
        'id': post.id,
        'url': post.url,
        'text': post.text,
        'timestamp': dump_datetime(post.timestamp),
        'author': dump_user(post.author),
    }


def dump_token(access_token, refresh_token):
    return {
        'access_token': access_token,
        'refresh_token': refresh_token,
    }
