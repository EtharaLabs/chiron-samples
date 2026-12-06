from pydatalab.validation_types import DocumentInt, DocumentString
from pydantic import ConfigDict, BaseModel

__all__ = ("PeakInformation",)


class PeakInformation(BaseModel):
    model_config = ConfigDict(coerce_numbers_to_str=True)
    positions: list[float] | None = None
    intensities: list[float] | None = None
    widths: list[float] | None = None
    hkls: list[tuple[DocumentInt, DocumentInt, DocumentInt]] | None = None
    theoretical: bool = False
