"""JSON representations shared by the API models."""
from datetime import datetime
from typing import Annotated
from bson import ObjectId
from pydantic import AnyUrl, PlainSerializer, UrlConstraints

WebUrl = Annotated[AnyUrl, UrlConstraints(preserve_empty_path=True), PlainSerializer(str)]

JSONDateTime = Annotated[datetime, PlainSerializer(lambda value: value.isoformat(), when_used='json')]


def json_fallback(value):
    if isinstance(value, ObjectId):
        return str(value)
    raise TypeError(f'Type {type(value)} not serializable')
