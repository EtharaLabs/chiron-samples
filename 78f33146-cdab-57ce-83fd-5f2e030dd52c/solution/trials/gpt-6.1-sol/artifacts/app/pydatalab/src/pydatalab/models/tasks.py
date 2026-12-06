from pydatalab.validation_types import DocumentInt, DocumentString
from pydatalab.serialization import JSONDateTime
from pydantic import ConfigDict
from datetime import datetime, timezone
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from pydatalab.models.utils import PyObjectId


class TaskStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    READY = "ready"
    ERROR = "error"


class TaskType(str, Enum):
    EXPORT = "export"
    BLOCK_PROCESSING = "block_processing"


class TaskStage(BaseModel):
    model_config = ConfigDict(coerce_numbers_to_str=True)
    timestamp: JSONDateTime = Field(..., description='When this stage occurred')
    message: DocumentString = Field(..., description='Description of this processing stage')
    level: Literal['info', 'warning', 'error'] = Field(default='info', description='Severity level of this stage')
    detail: DocumentString | None = Field(None, description='Optional detailed information about this stage')


class TaskSpec(BaseModel):
    model_config = ConfigDict(coerce_numbers_to_str=True)
    pass


class ExportTaskSpec(TaskSpec):
    collection_id: DocumentString | None = Field(None, description='Collection ID being exported')
    item_id: DocumentString | None = Field(None, description='Item ID being exported')
    export_type: DocumentString = Field(..., description='Type of export: collection/item/graph')
    file_path: DocumentString | None = Field(None, description='Path to generated .eln file')
    stages: list[TaskStage] = Field(default_factory=list, description='Timestamped processing stages')


class BlockProcessingTaskSpec(TaskSpec):
    item_id: DocumentString = Field(..., description='Item ID containing the block')
    block_id: DocumentString = Field(..., description='Block ID being processed')
    stages: list[TaskStage] = Field(default_factory=list, description='Timestamped processing stages')


class Task(BaseModel):
    task_id: DocumentString = Field(..., description='Unique identifier for the task')
    type: TaskType = Field(..., description='Type of task')
    status: TaskStatus = Field(default=TaskStatus.PENDING, description='Current status')
    creator_id: PyObjectId = Field(..., description='ID of the user who created the task')
    created_at: JSONDateTime = Field(default_factory=lambda: datetime.now(tz=timezone.utc), description='When the task was created')
    completed_at: JSONDateTime | None = Field(None, description='When completed')
    error_message: DocumentString | None = Field(None, description='Error message if status is ERROR')
    spec: ExportTaskSpec | BlockProcessingTaskSpec = Field(..., description='Task-specific data', validate_default=True)

    @field_validator('spec', mode='before')
    def validate_spec_type(cls, v, info):
        task_type = info.data.get("type")

        if task_type == TaskType.EXPORT:
            if not isinstance(v, ExportTaskSpec):
                return ExportTaskSpec(**v) if isinstance(v, dict) else v
        elif task_type == TaskType.BLOCK_PROCESSING:
            if not isinstance(v, BlockProcessingTaskSpec):
                return BlockProcessingTaskSpec(**v) if isinstance(v, dict) else v

        return v

    model_config = ConfigDict(coerce_numbers_to_str=True, use_enum_values=True)
