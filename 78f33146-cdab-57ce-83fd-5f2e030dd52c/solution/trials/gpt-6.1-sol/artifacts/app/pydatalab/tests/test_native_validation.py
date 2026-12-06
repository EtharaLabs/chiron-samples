"""Compatibility checks for the native validation and settings paths."""
import copy
import json
from datetime import datetime, timezone

import pytest
from pydantic import BaseModel, TypeAdapter, ValidationError

from pydatalab.config import ServerConfig
from pydatalab.models import Sample
from pydatalab.models.utils import Constituent, HumanReadableIdentifier, IsoformatDateTime, PyObjectId
from pydatalab.validation_errors import format_validation_error


def test_native_custom_types_and_repeated_conversion():
    identifier = HumanReadableIdentifier('  sample-1  ')
    assert HumanReadableIdentifier(identifier) == 'sample-1'
    assert TypeAdapter(HumanReadableIdentifier).json_schema()['pattern']
    oid = TypeAdapter(PyObjectId).validate_python({'$oid': '0123456789ab0123456789ab'})
    assert TypeAdapter(PyObjectId).validate_python(oid) == oid
    assert TypeAdapter(PyObjectId).json_schema() == {'type': 'string'}
    date = TypeAdapter(IsoformatDateTime).validate_python('2000-01-02T00:00:00')
    assert date == datetime(2000, 1, 2, tzinfo=timezone.utc)
    assert TypeAdapter(IsoformatDateTime).dump_json(date) == b'"2000-01-02T00:00:00+00:00"'
    assert TypeAdapter(IsoformatDateTime).json_schema()['format'] == 'date-time'


def test_input_ownership_and_nullable_defaults():
    payload = {'item': {'type': 'samples', 'item_id': 'parent'}, 'quantity': None}
    original = copy.deepcopy(payload)
    for _ in range(2):
        Constituent.model_validate(payload)
        assert payload == original
    sample = Sample(item_id='sample')
    assert sample.description is None
    assert 'description' not in sample.model_dump(exclude_none=True)
    assert isinstance(sample, BaseModel)


def test_error_rendering():
    with pytest.raises(ValidationError) as error:
        Sample(item_id='!')
    assert format_validation_error(error.value).startswith('1 validation error for Sample\nitem_id\n  string does not match regex')


def test_settings_source_precedence(tmp_path, monkeypatch):
    config = tmp_path / 'config.json'
    config.write_text(json.dumps({'APP_URL': 'file', 'SESSION_LIFETIME': 10}))
    dotenv = tmp_path / '.env'
    dotenv.write_text('PYDATALAB_APP_URL=dotenv\nUNRELATED=ignored\n')
    secrets = tmp_path / 'secrets'
    secrets.mkdir()
    (secrets / 'pydatalab_app_url').write_text('secret')
    monkeypatch.setenv('PYDATALAB_CONFIG_FILE', str(config))
    monkeypatch.setenv('PYDATALAB_APP_URL', 'environment')
    def settings(**kwargs):
        return ServerConfig(_env_file=dotenv, _secrets_dir=secrets, **kwargs)
    assert settings(APP_URL='explicit').APP_URL == 'explicit'
    assert settings().APP_URL == 'environment'
    monkeypatch.delenv('PYDATALAB_APP_URL')
    assert settings().APP_URL == 'dotenv'
    dotenv.write_text('UNRELATED=ignored\n')
    loaded = settings()
    assert loaded.APP_URL == 'file'
    assert 'UNRELATED' not in loaded.model_dump()
    config.write_text('{}')
    assert settings().APP_URL == 'secret'
    loaded.update({'app_url': 'updated'})
    assert loaded.APP_URL == 'updated'


def test_failed_settings_assignment_preserves_prior_values():
    settings = ServerConfig(REMOTE_CACHE_MIN_AGE=5, REMOTE_CACHE_MAX_AGE=10)
    with pytest.raises(RuntimeError):
        settings.update({'REMOTE_CACHE_MIN_AGE': 20})
    assert settings.REMOTE_CACHE_MIN_AGE == 5


def test_document_scalar_coercions():
    sample = Sample(item_id='coercion', name=True, version=2.9)
    assert sample.name == 'True'
    assert sample.version == 2
    assert Sample.model_validate(sample.model_dump()).model_dump() == sample.model_dump()


def test_urls_keep_original_empty_path_representation():
    from pydatalab.config import DeploymentMetadata
    metadata = DeploymentMetadata(homepage='https://example.org')
    assert metadata.model_dump()['homepage'] == 'https://example.org'
