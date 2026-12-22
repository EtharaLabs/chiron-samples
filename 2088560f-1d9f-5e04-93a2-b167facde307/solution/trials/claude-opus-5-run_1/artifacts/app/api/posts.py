from typing import Annotated

from fastapi import APIRouter, Query

from api.auth import CurrentSession, TokenAuthUser
from api.errors import abort
from api.models import Post, User
from api.pagination import paginated_response
from api.responses import EmptyResponse
from api.schemas import DateTimePaginationSchema, PostSchema, UpdatePostSchema
from api.serializers import dump_post

posts = APIRouter()

# the original answered HEAD requests for every GET route
GET = ['GET', 'HEAD']

PostPagination = Annotated[DateTimePaginationSchema, Query()]


@posts.post('/posts', status_code=201)
def new(args: PostSchema, user: TokenAuthUser, session: CurrentSession):
    """Create a new post"""
    post = Post(author=user, **args.model_dump(exclude_unset=True))
    session.add(post)
    session.commit()
    return dump_post(post)


@posts.api_route('/posts/{id:int}', methods=GET)
def get(id: int, user: TokenAuthUser, session: CurrentSession):
    """Retrieve a post by id"""
    return dump_post(session.get(Post, id) or abort(404))


@posts.api_route('/posts', methods=GET)
def all(user: TokenAuthUser, session: CurrentSession,
        pagination: PostPagination):
    """Retrieve all posts"""
    return paginated_response(session, Post.select(), pagination, dump_post,
                              order_by=Post.timestamp,
                              order_direction='desc')


@posts.api_route('/users/{id:int}/posts', methods=GET)
def user_all(id: int, user: TokenAuthUser, session: CurrentSession,
             pagination: PostPagination):
    """Retrieve all posts from a user"""
    post_author = session.get(User, id) or abort(404)
    return paginated_response(session, post_author.posts.select(), pagination,
                              dump_post, order_by=Post.timestamp,
                              order_direction='desc')


@posts.put('/posts/{id:int}')
def put(data: UpdatePostSchema, id: int, user: TokenAuthUser,
        session: CurrentSession):
    """Edit a post"""
    post = session.get(Post, id) or abort(404)
    if post.author != user:
        abort(403)
    post.update(data.fields_sent())
    session.commit()
    return dump_post(post)


@posts.delete('/posts/{id:int}', status_code=204)
def delete(id: int, user: TokenAuthUser, session: CurrentSession):
    """Delete a post"""
    post = session.get(Post, id) or abort(404)
    if post.author != user:
        abort(403)
    session.delete(post)
    session.commit()
    return EmptyResponse(media_type='text/html; charset=utf-8')


@posts.api_route('/feed', methods=GET)
def feed(user: TokenAuthUser, session: CurrentSession,
         pagination: PostPagination):
    """Retrieve the user's post feed"""
    return paginated_response(session, user.followed_posts_select(),
                              pagination, dump_post, order_by=Post.timestamp,
                              order_direction='desc')
