import secrets
from urllib.parse import urlencode

import requests
from fastapi import APIRouter, Request

from api.auth import BasicAuthUser, CurrentSession, TokenAuthUser
from api.config import settings
from api.email import send_email
from api.errors import abort
from api.models import Token, User
from api.responses import APIJSONResponse, EmptyResponse
from api.schemas import OAuth2Schema, PasswordResetRequestSchema, \
    PasswordResetSchema, TokenSchema
from api.serializers import dump_token
from api.session import load_session, session_cookie

tokens = APIRouter()

# the original answered HEAD requests for every GET route
GET = ['GET', 'HEAD']


def token_response(token):
    headers = {}
    if settings.REFRESH_TOKEN_IN_COOKIE:
        samesite = 'Strict'
        if settings.USE_CORS:  # pragma: no branch
            samesite = 'None'
        headers['Set-Cookie'] = (
            f'refresh_token={token.refresh_token}; Secure; HttpOnly; '
            f'Path=/api/tokens; SameSite={samesite}')
    return APIJSONResponse(dump_token(
        token.access_token_jwt,
        token.refresh_token if settings.REFRESH_TOKEN_IN_BODY else None,
    ), status_code=200, headers=headers)


@tokens.post('/tokens')
def new(user: BasicAuthUser, session: CurrentSession):
    """Create new access and refresh tokens

    The refresh token is returned in the body of the request or as a hardened
    cookie, depending on configuration. A cookie should be used when the
    client is running in an insecure environment such as a web browser, and
    cannot adequately protect the refresh token against unauthorized access.
    """
    token = user.generate_auth_token()
    session.add(token)
    Token.clean(session)  # keep token table clean of old tokens
    session.commit()
    return token_response(token)


@tokens.put('/tokens')
def refresh(args: TokenSchema, request: Request, session: CurrentSession):
    """Refresh an access token

    The client has the option to pass the refresh token in the body of the
    request or in a `refresh_token` cookie. The access token must be passed in
    the body of the request.
    """
    access_token_jwt = args.access_token
    refresh_token = args.refresh_token \
        if 'refresh_token' in args.model_fields_set \
        else request.cookies.get('refresh_token')
    if not access_token_jwt or not refresh_token:
        abort(401)
    token = User.verify_refresh_token(session, refresh_token, access_token_jwt)
    if not token:
        abort(401)
    token.expire()
    new_token = token.user.generate_auth_token()
    session.add_all([token, new_token])
    session.commit()
    return token_response(new_token)


@tokens.delete('/tokens', status_code=204)
def revoke(user: TokenAuthUser, request: Request, session: CurrentSession):
    """Revoke an access token"""
    access_token_jwt = request.headers['Authorization'].split()[1]
    token = Token.from_jwt(session, access_token_jwt)
    if not token:  # pragma: no cover
        abort(401)
    token.expire()
    session.commit()
    return EmptyResponse()


@tokens.post('/tokens/reset', status_code=204)
def reset(args: PasswordResetRequestSchema, session: CurrentSession):
    """Request a password reset token"""
    user = session.scalar(User.select().filter_by(email=args.email))
    if user is not None:
        reset_token = user.generate_reset_token()
        reset_url = settings.PASSWORD_RESET_URL + '?token=' + reset_token
        send_email(args.email, 'Reset Your Password', 'reset',
                   username=user.username, token=reset_token, url=reset_url)
    return EmptyResponse()


@tokens.put('/tokens/reset', status_code=204)
def password_reset(args: PasswordResetSchema, session: CurrentSession):
    """Reset a user password"""
    user = User.verify_reset_token(session, args.token)
    if user is None:
        abort(400)
    user.password = args.new_password
    session.commit()
    return EmptyResponse()


@tokens.api_route('/tokens/oauth2/{provider}', methods=GET, status_code=302)
def oauth2_authorize(provider: str):
    """Initiate OAuth2 authentication with a third-party provider"""
    provider_data = settings.OAUTH2_PROVIDERS.get(provider)
    if provider_data is None:
        abort(404)
    state = secrets.token_urlsafe(16)
    qs = urlencode({
        'client_id': provider_data['client_id'],
        'redirect_uri': settings.OAUTH2_REDIRECT_URI.format(provider=provider),
        'response_type': 'code',
        'scope': ' '.join(provider_data['scopes']),
        'state': state,
    })
    return APIJSONResponse({}, status_code=302, headers={
        'Location': provider_data['authorize_url'] + '?' + qs,
        'Vary': 'Cookie',
        'Set-Cookie': session_cookie({'oauth2_state': state}),
    })


@tokens.post('/tokens/oauth2/{provider}')
def oauth2_new(args: OAuth2Schema, provider: str, request: Request,
               session: CurrentSession):
    """Create new access and refresh tokens with OAuth2 authentication

    The refresh token is returned in the body of the request or as a hardened
    cookie, depending on configuration. A cookie should be used when the
    client is running in an insecure environment such as a web browser, and
    cannot adequately protect the refresh token against unauthorized access.
    """
    provider_data = settings.OAUTH2_PROVIDERS.get(provider)
    if provider_data is None:
        abort(404)
    if args.state != load_session(request).get('oauth2_state'):
        abort(401, headers={'Vary': 'Cookie'})
    response = requests.post(provider_data['access_token_url'], data={
        'client_id': provider_data['client_id'],
        'client_secret': provider_data['client_secret'],
        'code': args.code,
        'grant_type': 'authorization_code',
        'redirect_uri': settings.OAUTH2_REDIRECT_URI.format(provider=provider),
    }, headers={'Accept': 'application/json'})
    if response.status_code != 200:
        abort(401, headers={'Vary': 'Cookie'})
    oauth2_token = response.json().get('access_token')
    if not oauth2_token:
        abort(401, headers={'Vary': 'Cookie'})
    response = requests.get(provider_data['get_user']['url'], headers={
        'Authorization': 'Bearer ' + oauth2_token,
        'Accept': 'application/json',
    })
    if response.status_code != 200:
        abort(401, headers={'Vary': 'Cookie'})
    email = provider_data['get_user']['email'](response.json())
    user = session.scalar(User.select().where(User.email == email))
    if user is None:
        user = User(email=email, username=email.split('@')[0])
        session.add(user)
    token = user.generate_auth_token()
    session.add(token)
    Token.clean(session)  # keep token table clean of old tokens
    session.commit()
    token_result = token_response(token)
    token_result.headers.append('Vary', 'Cookie')
    return token_result
