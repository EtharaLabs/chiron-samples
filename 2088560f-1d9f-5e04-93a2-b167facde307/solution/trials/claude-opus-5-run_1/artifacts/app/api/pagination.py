"""Pagination of the collections that the API returns."""

import sqlalchemy as sqla

from api.errors import abort


def paginated_response(session, select_query, pagination, schema,
                       max_limit=25, order_by=None, order_direction='asc'):
    """Return a page of the given query, in the envelope that the API uses
    for collections of resources."""
    if order_by is not None:
        o = order_by.desc() if order_direction == 'desc' else order_by
        select_query = select_query.order_by(o)

    count = session.scalar(sqla.select(
        sqla.func.count()).select_from(select_query.subquery()))

    limit = pagination.limit if pagination.limit is not None else max_limit
    offset = pagination.offset
    after = pagination.after
    if limit > max_limit:
        limit = max_limit
    if after is not None:
        if offset is not None or order_by is None:
            abort(400)
        if order_direction != 'desc':
            order_condition = order_by > after
            offset_condition = order_by <= after
        else:
            order_condition = order_by < after
            offset_condition = order_by >= after
        query = select_query.limit(limit).filter(order_condition)
        offset = session.scalar(sqla.select(
            sqla.func.count()).select_from(select_query.filter(
                offset_condition).subquery()))
    else:
        if offset is None:
            offset = 0
        if offset < 0 or (count > 0 and offset >= count) or limit <= 0:
            abort(400)

        query = select_query.limit(limit).offset(offset)

    data = session.scalars(query).all()
    return {'data': [schema(item) for item in data], 'pagination': {
        'offset': offset,
        'limit': limit,
        'count': len(data),
        'total': count,
    }}
