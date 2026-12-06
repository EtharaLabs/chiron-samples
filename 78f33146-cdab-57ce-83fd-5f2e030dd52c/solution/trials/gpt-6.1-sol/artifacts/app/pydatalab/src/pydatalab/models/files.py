from pydatalab.validation_types import DocumentInt, DocumentString
from typing import Literal
from typing import Any

from pydantic import ConfigDict, BaseModel, Field

from pydatalab.models.entries import Entry
from pydatalab.models.traits import HasOwner, HasRevisionControl
from pydatalab.models.utils import IsoformatDateTime


class FileChecksums(BaseModel):
    """Content checksums for a file."""
    model_config = ConfigDict(coerce_numbers_to_str=True)

    md5: DocumentString
    """The MD5 hex digest of the file contents."""

    sha256: DocumentString
    """The SHA-256 hex digest of the file contents."""


class File(Entry, HasOwner, HasRevisionControl):
    """A model for representing a file that has been tracked or uploaded to datalab."""

    type: Literal['files'] = Field('files', json_schema_extra={'pattern': '^files$'})

    size: DocumentInt | None = None
    """The size of the file on disk in bytes."""

    last_modified_remote: IsoformatDateTime | None = None
    """The last date/time at which the remote file was modified."""

    item_ids: list[DocumentString]
    """A list of item IDs associated with this file."""

    blocks: list[DocumentString]
    """A list of block IDs associated with this file."""

    name: DocumentString
    """The filename on disk."""

    extension: DocumentString
    """The file extension that the file was uploaded with."""

    original_name: DocumentString | None = None
    """The raw filename as uploaded."""

    location: DocumentString | None = None
    """The location of the file on disk."""

    url_path: DocumentString | None = None
    """The path to a remote file."""

    source: DocumentString | None = None
    """The source of the file, e.g. 'remote' or 'uploaded'."""

    time_added: IsoformatDateTime
    """The timestamp for the original file upload."""

    metadata: dict[Any, Any] | None = None
    """Any additional metadata."""

    representation: Any | None = None

    source_server_name: DocumentString | None = None
    """The server name at which the file is stored."""

    source_path: DocumentString | None = None
    """The path to the file on the remote resource."""

    is_live: bool
    """Whether or not the file should be watched for future updates."""

    checksums: FileChecksums | None = None
    """Content checksums (MD5 and SHA-256) of the file."""
