"""Render validation failures in the API's established error format."""
from pydantic import BaseModel, ValidationError
from enum import Enum
from typing import get_args
import ast


def _model_type(title):
    pending = list(BaseModel.__subclasses__())
    while pending:
        cls = pending.pop()
        if cls.__name__ == title:
            return cls
        pending.extend(cls.__subclasses__())


def _enum_type(annotation):
    if isinstance(annotation, type) and issubclass(annotation, Enum):
        return annotation
    return next((found for arg in get_args(annotation) if (found := _enum_type(arg))), None)



def validation_errors(exc: ValidationError) -> list[dict]:
    result = []
    for error in exc.errors(include_url=False):
        kind, message = error['type'], error['msg']
        context = error.get('ctx', {})
        loc = tuple(part for part in error['loc'] if not str(part).startswith('function-')) or ('__root__',)
        if error.get('input', object()) is None and kind != 'missing':
            message, kind, context = 'none is not an allowed value', 'type_error.none.not_allowed', {}
        elif kind == 'enum':
            model = _model_type(exc.title)
            field = model.model_fields.get(loc[0]) if model else None
            enum = _enum_type(field.annotation) if field else None
            if enum:
                members = list(enum)
                message = 'value is not a valid enumeration member; permitted: ' + ', '.join(repr(member.value) for member in members)
                kind, context = 'type_error.enum', {'enum_values': members}
        elif kind == 'literal_error':
            permitted = ast.literal_eval(context['expected'])
            permitted = permitted if isinstance(permitted, tuple) else (permitted,)
            message = 'unexpected value; permitted: ' + ', '.join(map(repr, permitted))
            kind, context = 'value_error.const', {'given': error['input'], 'permitted': permitted}
        elif kind == 'value_error':
            message, kind = str(context['error']), 'value_error'
            context = {}
        elif kind == 'missing':
            message, kind = 'field required', 'value_error.missing'
        elif kind == 'string_pattern_mismatch':
            message, kind = f'string does not match regex "{context["pattern"]}"', 'value_error.str.regex'
        elif kind in ('string_too_short', 'string_too_long'):
            short = kind == 'string_too_short'
            limit = context['min_length' if short else 'max_length']
            message = f'ensure this value has at {"least" if short else "most"} {limit} characters'
            kind = 'value_error.any_str.' + ('min_length' if short else 'max_length')
            context = {'limit_value': limit}
        elif kind in ('int_parsing', 'int_type', 'float_parsing', 'float_type', 'string_type', 'bool_parsing', 'bool_type', 'list_type', 'dict_type', 'model_type'):
            target = {'int_parsing': 'integer', 'int_type': 'integer', 'float_parsing': 'float', 'float_type': 'float', 'string_type': 'str', 'bool_parsing': 'bool', 'bool_type': 'bool', 'list_type': 'list', 'dict_type': 'dict', 'model_type': 'dict'}[kind]
            message = {'str': 'str type expected', 'bool': 'value could not be parsed to a boolean', 'list': 'value is not a valid list', 'dict': 'value is not a valid dict'}.get(target, f'value is not a valid {target}')
            kind, context = 'type_error.' + target, {}
        elif kind == 'extra_forbidden':
            message, kind, context = 'extra fields not permitted', 'value_error.extra', {}
        elif kind in ('greater_than_equal', 'greater_than', 'less_than_equal', 'less_than'):
            op = {'greater_than_equal': ('ge', 'greater than or equal to', 'not_ge'), 'greater_than': ('gt', 'greater than', 'not_gt'), 'less_than_equal': ('le', 'less than or equal to', 'not_le'), 'less_than': ('lt', 'less than', 'not_lt')}[kind]
            limit = context[op[0]]
            message, kind, context = f'ensure this value is {op[1]} {limit}', 'value_error.number.' + op[2], {'limit_value': limit}
        result.append(dict(loc=loc, msg=message, type=kind, **({'ctx': context} if context else {})))
    return result


def format_validation_error(exc: ValidationError) -> str:
    errors = validation_errors(exc)
    count = len(errors)
    header = f'{count} validation error{"s" if count != 1 else ""} for {exc.title}'
    rows = []
    for error in errors:
        detail = error['type']
        for name, value in error.get('ctx', {}).items():
            detail += f'; {name}={value}'
        rows.append(' -> '.join(map(str, error['loc'])) + '\n  ' + error['msg'] + ' (type=' + detail + ')')
    return header + '\n' + '\n'.join(rows)


def exception_message(exc: Exception) -> str:
    """Keep validation failures consistent when a handler accepts any exception."""
    return format_validation_error(exc) if isinstance(exc, ValidationError) else str(exc)
