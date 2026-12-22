from typing import Literal

from pydantic import Field

from pydatalab.models.items import Item
from pydatalab.models.traits import HasSubstanceInfo, HasSynthesisInfo
from pydatalab.models.utils import IsoformatDateTime, StartingMaterialsStatus


class StartingMaterial(Item, HasSynthesisInfo, HasSubstanceInfo):
    """A model for representing a starting material, i.e., a chemical or precursor held
    in the lab's inventory, from which samples are made.

    The model mixes container-level and substance-level information and can be used to
    represent either depending on preference.
    """

    type: Literal["starting_materials"] = Field(
        "starting_materials", json_schema_extra={"pattern": "^starting_materials$"}
    )

    barcode: str | None = Field(None, alias="Barcode", title="Barcode")
    """A unique barcode provided by an external source, e.g., cheminventory."""

    date: IsoformatDateTime | None = Field(None, alias="Date Acquired", title="Date Acquired")
    """The date the item was acquired"""

    date_opened: IsoformatDateTime | None = Field(
        None, alias="Date opened", title="Date Opened"
    )
    """The date the item was opened"""

    chemical_purity: str | None = Field(
        None, alias="Chemical purity", title="Chemical Purity"
    )
    """The chemical purity of this container with regards to the defined substance."""

    full_percent: str | None = Field(None, alias="Full %", title="Full %")
    """The amount of the defined substance remaining in the container, expressed as a percentage."""

    name: str | None = Field(None, alias="Container Name", title="Container Name")
    """The name of the substance in the container."""

    size: str | None = Field(None, alias="Container Size", title="Container Size")
    """The total size of the container, in units of `size_unit`."""

    size_unit: str | None = Field(None, alias="Unit", title="Unit")
    """Units for the 'size' field."""

    supplier: str | None = Field(None, alias="Supplier", title="Supplier")
    """Supplier or manufacturer of the chemical."""

    location: str | None = Field(None, alias="Location", title="Location")
    """The place where the container is located."""

    comment: str | None = Field(None, alias="Comments", title="Comments")
    """Any additional comments or notes about the container."""

    status: StartingMaterialsStatus = Field(default=StartingMaterialsStatus.AVAILABLE)
    """The status of the starting materials, indicating its current state."""
