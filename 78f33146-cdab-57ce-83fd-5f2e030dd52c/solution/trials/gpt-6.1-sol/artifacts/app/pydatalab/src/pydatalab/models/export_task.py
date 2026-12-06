from pydatalab.validation_types import DocumentInt, DocumentString
from pydatalab.serialization import JSONDateTime
from pydantic import ConfigDict
from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field

from pydatalab.models.utils import PyObjectId


class ExportStatus(str, Enum):
    """Status of an export task."""

    PENDING = "pending"
    PROCESSING = "processing"
    READY = "ready"
    ERROR = "error"


class ExportTask(BaseModel):
    """Model for an export task."""

    task_id: DocumentString = Field(..., description='Unique identifier for the export task')
    collection_id: DocumentString | None = Field(None, description='ID of the collection being exported')
    item_id: DocumentString | None = Field(None, description='ID of the item being exported')
    export_type: DocumentString = Field(default='collection', description="Type of export: 'collection' or 'item' or 'graph'")
    status: ExportStatus = Field(default=ExportStatus.PENDING, description='Current status of the task')
    creator_id: PyObjectId = Field(..., description='ID of the user who created the export')
    created_at: JSONDateTime = Field(default_factory=lambda: datetime.now(tz=timezone.utc), description='When the task was created')
    completed_at: JSONDateTime | None = Field(None, description='When the task was completed')
    file_path: DocumentString | None = Field(None, description='Path to the generated .eln file')
    error_message: DocumentString | None = Field(None, description='Error message if status is ERROR')

    model_config = ConfigDict(coerce_numbers_to_str=True, use_enum_values=True)
