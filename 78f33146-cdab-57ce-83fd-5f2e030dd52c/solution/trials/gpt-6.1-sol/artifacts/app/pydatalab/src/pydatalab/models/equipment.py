from pydatalab.validation_types import DocumentInt, DocumentString
from typing import Literal
from pydantic import Field

from pydatalab.models.items import Item
from pydatalab.models.utils import (
    EquipmentStatus,
)


class Equipment(Item):
    """A model for representing a piece of equipment.

    Equipment represents an instrument or apparatus in the lab, which can be linked to
    the items measured on it.
    """

    type: Literal['equipment'] = Field('equipment', json_schema_extra={'pattern': '^equipment$'})

    serial_numbers: DocumentString | None = None
    """A string describing one or more serial numbers for the instrument."""

    manufacturer: DocumentString | None = None
    """The manufacturer of this piece of equipment"""

    location: DocumentString | None = None
    """Place where the equipment is located"""

    contact: DocumentString | None = None
    """Contact information for equipment (e.g., email address or phone number)."""

    status: EquipmentStatus = Field(default=EquipmentStatus.WORKING)
    """The status of the equipment, indicating its current state."""
