from typing import Annotated

from fastapi import APIRouter, Query

from api.auth import CurrentSession, TokenAuthUser
from api.errors import abort
from api.models import User
from api.pagination import paginated_response
from api.responses import EmptyResponse
from api.schemas import StringPaginationSchema, UpdateUserSchema, UserSchema
from api.serializers import dump_user

users = APIRouter()

# the original answered HEAD requests for every GET route
GET = ['GET', 'HEAD']

UserPagination = Annotated[StringPaginationSchema, Query()]


@users.post('/users', status_code=201)
def new(args: UserSchema, session: CurrentSession):
    """Register a new user"""
    user = User(**args.model_dump(exclude_unset=True))
    session.add(user)
    session.commit()
    return dump_user(user)


@users.api_route('/users', methods=GET)
def all(user: TokenAuthUser, session: CurrentSession,
        pagination: UserPagination):
    """Retrieve all users"""
    return paginated_response(session, User.select(), pagination, dump_user)


@users.api_route('/users/{id:int}', methods=GET)
def get(id: int, user: TokenAuthUser, session: CurrentSession):
    """Retrieve a user by id"""
    return dump_user(session.get(User, id) or abort(404))


@users.api_route('/users/{username}', methods=GET)
def get_by_username(username: str, user: TokenAuthUser,
                    session: CurrentSession):
    """Retrieve a user by username"""
    return dump_user(session.scalar(
        User.select().filter_by(username=username)) or abort(404))


@users.api_route('/me', methods=GET)
def me(user: TokenAuthUser):
    """Retrieve the authenticated user"""
    return dump_user(user)


@users.put('/me')
def put(data: UpdateUserSchema, user: TokenAuthUser, session: CurrentSession):
    """Edit user information"""
    data = data.fields_sent()
    if 'password' in data and ('old_password' not in data or
                               not user.verify_password(data['old_password'])):
        abort(400)
    user.update(data)
    session.commit()
    return dump_user(user)


@users.api_route('/me/following', methods=GET)
def my_following(user: TokenAuthUser, session: CurrentSession,
                 pagination: UserPagination):
    """Retrieve the users the logged in user is following"""
    return paginated_response(session, user.following.select(), pagination,
                              dump_user, order_by=User.username)


@users.api_route('/me/followers', methods=GET)
def my_followers(user: TokenAuthUser, session: CurrentSession,
                 pagination: UserPagination):
    """Retrieve the followers of the logged in user"""
    return paginated_response(session, user.followers.select(), pagination,
                              dump_user, order_by=User.username)


@users.api_route('/me/following/{id:int}', methods=GET, status_code=204)
def is_followed(id: int, user: TokenAuthUser, session: CurrentSession):
    """Check if a user is followed"""
    followed_user = session.get(User, id) or abort(404)
    if not user.is_following(followed_user):
        abort(404)
    return EmptyResponse()


@users.post('/me/following/{id:int}', status_code=204)
def follow(id: int, user: TokenAuthUser, session: CurrentSession):
    """Follow a user"""
    followed_user = session.get(User, id) or abort(404)
    if user.is_following(followed_user):
        abort(409)
    user.follow(followed_user)
    session.commit()
    return EmptyResponse()


@users.delete('/me/following/{id:int}', status_code=204)
def unfollow(id: int, user: TokenAuthUser, session: CurrentSession):
    """Unfollow a user"""
    unfollowed_user = session.get(User, id) or abort(404)
    if not user.is_following(unfollowed_user):
        abort(409)
    user.unfollow(unfollowed_user)
    session.commit()
    return EmptyResponse()


@users.api_route('/users/{id:int}/following', methods=GET)
def following(id: int, user: TokenAuthUser, session: CurrentSession,
              pagination: UserPagination):
    """Retrieve the users this user is following"""
    followed_user = session.get(User, id) or abort(404)
    return paginated_response(session, followed_user.following.select(),
                              pagination, dump_user, order_by=User.username)


@users.api_route('/users/{id:int}/followers', methods=GET)
def followers(id: int, user: TokenAuthUser, session: CurrentSession,
              pagination: UserPagination):
    """Retrieve the followers of the user"""
    followed_user = session.get(User, id) or abort(404)
    return paginated_response(session, followed_user.followers.select(),
                              pagination, dump_user, order_by=User.username)
