import datetime
import random
import string
from collections.abc import Callable
from enum import Enum
from functools import lru_cache, partial
from typing import Annotated, Any, TypeAlias

import pint
from bson.objectid import ObjectId
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    GetCoreSchemaHandler,
    GetJsonSchemaHandler,
    PlainSerializer,
    TypeAdapter,
    field_validator,
    model_validator,
)
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import CoreSchema, core_schema


class ItemType(str, Enum):
    """An enumeration of the types of items known by this implementation, should be made dynamic in the future."""

    SAMPLES = "samples"
    STARTING_MATERIALS = "starting_materials"


class ItemStatus(str, Enum):
    """An enumeration of the status of items"""

    ACTIVE = "active"
    PLANNED = "planned"
    DISPOSED = "disposed"
    COMPLETED = "completed"
    FAILED = "failed"
    OTHER = "other"


SampleStatus = ItemStatus
"""An enumeration of the status of samples"""


class CellStatus(str, Enum):
    """An enumeration of the status of cells"""

    ACTIVE = "active"
    PLANNED = "planned"
    DISPOSED = "disposed"
    CYCLED = "cycled"
    SHORTED = "shorted"
    DISMANTLED = "dismantled"
    OTHER = "other"


class EquipmentStatus(str, Enum):
    """An enumeration of the status of equipments"""

    WORKING = "working"
    BROKEN = "broken"
    BEING_FIXED = "being_fixed"
    DEFUNCT = "defunct"
    NOT_BEING_FIXED = "not_being_fixed"
    OTHER = "other"


class StartingMaterialsStatus(str, Enum):
    """An enumeration of the status of starting materials"""

    ORDERED = "ordered"
    DISPOSED = "disposed"
    PLANNED = "planned"
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    EXHAUSTED = "exhausted"
    OTHER = "other"


class KnownType(str, Enum):
    """An enumeration of the types of entry known by this implementation, should be made dynamic in the future."""

    SAMPLES = "samples"
    STARTING_MATERIALS = "starting_materials"
    BLOCKS = "blocks"
    FILES = "files"
    PEOPLE = "people"
    COLLECTIONS = "collections"


IDENTIFIER_REGEX = r"^(?:[a-zA-Z0-9]+|[a-zA-Z0-9][a-zA-Z0-9._-]+[a-zA-Z0-9])$"
"""A regex that matches identifiers that are url-safe and do not contain
leading or trailing punctuation.
"""


class ConstrainedStr(str):
    """A base class for the constrained strings used by this package.

    Subclasses set the class attributes below to describe their constraints;
    the corresponding pydantic core schema is derived from them, so the same
    rules apply both to model fields annotated with the subclass and to direct
    instantiation (e.g., `Refcode("grey:AAAAAA")`), which raises a
    `ValidationError` for invalid values.

    """

    min_length: int | None = None
    max_length: int | None = None
    strip_whitespace: bool = False
    to_lower: bool = False
    pattern: str | None = None

    def __new__(cls, value):
        return super().__new__(cls, cls._validator().validate_python(value))

    @classmethod
    @lru_cache(maxsize=None)
    def _validator(cls) -> TypeAdapter:
        """A cached validator for this type, used when instantiating it directly."""
        return TypeAdapter(cls)

    @classmethod
    def __get_pydantic_core_schema__(
        cls, source_type: Any, handler: GetCoreSchemaHandler
    ) -> CoreSchema:
        return core_schema.str_schema(
            min_length=cls.min_length,
            max_length=cls.max_length,
            strip_whitespace=cls.strip_whitespace,
            to_lower=cls.to_lower,
            pattern=cls.pattern,
            # Mirrors the permissive string coercion of numeric types applied
            # when these identifiers are provided by a client.
            coerce_numbers_to_str=True,
        )


class HumanReadableIdentifier(ConstrainedStr):
    """Used to constrain human-readable and URL-safe identifiers for items."""

    min_length = 1
    max_length = 40
    strip_whitespace = True
    to_lower = False
    pattern = IDENTIFIER_REGEX


class Refcode(HumanReadableIdentifier):
    pattern = r"^[a-z]{2,10}:" + IDENTIFIER_REGEX[1:]
    """A regex to match refcodes that have a lower-case prefix between 2-10 chars, followed by a colon,
    and then the normal rules for an ID (url-safe etc.).

    """

    @property
    def prefix(self):
        return self.split(":")[0]

    @property
    def identifier(self):
        return self.split(":")[1]


class UserRole(str, Enum):
    USER = "user"
    ADMIN = "admin"
    MANAGER = "manager"


class PintType(str):
    """A WIP attempt to create a custom pydantic field type for Pint quantities.
    The idea would eventually be to use TypeAlias to create physical/dimensionful pydantic fields.

    """

    Q = pint.Quantity

    def __init__(self, dimensions: str):
        self._dimensions = dimensions

    def validate(self, v):
        q = self.Q(v)
        if not q.check(self._dimensions):
            raise ValueError("Value {v} must have dimensions of mass, not {v.dimensions}")
        return q

    def __get_pydantic_core_schema__(
        self, source_type: Any, handler: GetCoreSchemaHandler
    ) -> CoreSchema:
        return core_schema.no_info_plain_validator_function(
            self.validate,
            serialization=core_schema.plain_serializer_function_ser_schema(
                str, return_schema=core_schema.str_schema(), when_used="json"
            ),
        )

    def __get_pydantic_json_schema__(
        self, schema: CoreSchema, handler: GetJsonSchemaHandler
    ) -> JsonSchemaValue:
        return {"type": "string"}


Mass: TypeAlias = PintType("[mass]")  # type: ignore # noqa
Volume: TypeAlias = PintType("[volume]")  # type: ignore # noqa


class PyObjectId(ObjectId):
    """A wrapper class for a BSON ObjectId that can be used as a Pydantic field type.

    Modified from "Getting started iwth MongoDB and FastAPI":
    https://www.mongodb.com/developer/languages/python/python-quickstart-fastapi/.

    """

    @classmethod
    def validate(cls, v):
        if isinstance(v, dict) and "$oid" in v:
            v = v["$oid"]

        if not ObjectId.is_valid(v):
            raise ValueError("Invalid ObjectId")

        return ObjectId(v)

    @classmethod
    def __get_pydantic_core_schema__(
        cls, source_type: Any, handler: GetCoreSchemaHandler
    ) -> CoreSchema:
        return core_schema.no_info_plain_validator_function(
            cls.validate,
            # ObjectIds are kept as-is when dumping to Python (they are stored
            # natively by MongoDB) and rendered as their hex string in JSON.
            serialization=core_schema.plain_serializer_function_ser_schema(
                str, return_schema=core_schema.str_schema(), when_used="json"
            ),
        )

    @classmethod
    def __get_pydantic_json_schema__(
        cls, schema: CoreSchema, handler: GetJsonSchemaHandler
    ) -> JsonSchemaValue:
        return {"type": "string"}


class IsoformatDateTime(datetime.datetime):
    """A datetime container that is more flexible than the pydantic default."""

    @classmethod
    def validate(cls, v) -> datetime.datetime | None:
        """Cast isoformat strings to datetimes and enforce UTC if tzinfo is missing."""
        if isinstance(v, str):
            if v in ["0", " "]:
                return None
            v = datetime.datetime.fromisoformat(v)

        if v.tzinfo is None:
            v = v.replace(tzinfo=datetime.timezone.utc)

        return v

    @classmethod
    def __get_pydantic_core_schema__(
        cls, source_type: Any, handler: GetCoreSchemaHandler
    ) -> CoreSchema:
        return core_schema.no_info_plain_validator_function(
            cls.validate,
            serialization=core_schema.plain_serializer_function_ser_schema(
                _isoformat, return_schema=core_schema.str_schema(), when_used="json"
            ),
        )

    @classmethod
    def __get_pydantic_json_schema__(
        cls, schema: CoreSchema, handler: GetJsonSchemaHandler
    ) -> JsonSchemaValue:
        return {"type": "string", "format": "date-time"}


def _isoformat(value: datetime.datetime | datetime.date | datetime.time) -> str:
    """Render a date/time in the ISO 8601 form served by the API."""
    return value.isoformat()


def to_json_encodable(value: Any) -> Any:
    """Recursively replace values that have no canonical JSON form with the
    representation served by the API.

    Used to serialize the loosely-typed (`dict`/`Any`) fields of the models,
    whose contents cannot be described to pydantic ahead of time, in the same
    way as their strongly-typed counterparts: ObjectIds and pint quantities
    become strings and date/times become ISO 8601 strings.

    """
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, pint.Quantity):
        return str(value)
    if isinstance(value, (datetime.datetime, datetime.date, datetime.time)):
        return _isoformat(value)
    if isinstance(value, Enum):
        return to_json_encodable(value.value)
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, dict):
        return {key: to_json_encodable(val) for key, val in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [to_json_encodable(val) for val in value]
    return value


_JSON_ENCODABLE_SERIALIZER = PlainSerializer(
    to_json_encodable, return_type=Any, when_used="json"
)
"""The serializer applied to loosely-typed model fields, see `to_json_encodable`."""

JSONEncodableAny: TypeAlias = Annotated[Any, _JSON_ENCODABLE_SERIALIZER]
"""An `Any` field whose contents are made JSON-encodable on serialization."""

JSONEncodableDict: TypeAlias = Annotated[dict, _JSON_ENCODABLE_SERIALIZER]
"""A `dict` field whose contents are made JSON-encodable on serialization."""


class RefCodeFactory:
    refcode_generator: Callable

    @classmethod
    def generate(self):
        from pydatalab.config import CONFIG

        return f"{CONFIG.IDENTIFIER_PREFIX}:{self.refcode_generator()}"


def random_uppercase(length: int = 6):
    return "".join(random.choices(string.ascii_uppercase, k=length))  # noqa: S311


class RandomAlphabeticalRefcodeFactory(RefCodeFactory):
    refcode_generator = partial(random_uppercase, length=6)


def generate_unique_refcode():
    """Generates a unique refcode for an item using the configured convention."""
    from pydatalab.config import CONFIG
    from pydatalab.mongo import get_database

    refcode = f"{CONFIG.REFCODE_GENERATOR.generate()}"
    try:
        while get_database().items.find_one({"refcode": refcode}):
            refcode = f"{CONFIG.IDENTIFIER_PREFIX}:{CONFIG.REFCODE_GENERATOR.generate()}"
    except Exception as exc:
        raise RuntimeError(f"Cannot check refcode for uniqueness: {exc}")

    return refcode


class InlineSubstance(BaseModel):
    name: str
    chemform: str | None = None


class EntryReference(BaseModel):
    """A reference to a database entry by ID and type.

    Can include additional arbitarary metadata useful for
    inlining the item data.

    """

    model_config = ConfigDict(extra="allow")

    __pydantic_extra__: dict[str, JSONEncodableAny]

    type: str
    name: str | None = None
    immutable_id: PyObjectId | None = None
    item_id: HumanReadableIdentifier | None = None
    refcode: Refcode | None = None
    chemform: str | None = None

    @model_validator(mode="after")
    def check_id_fields(self):
        """Check that at least one of the possible identifier fields is provided."""
        id_fields = ("immutable_id", "item_id", "refcode")

        if all(getattr(self, f, None) is None for f in id_fields):
            raise ValueError(f"Must provide at least one of {id_fields!r}")

        return self


class Constituent(BaseModel):
    """A constituent of a sample."""

    item: EntryReference | InlineSubstance
    """A reference to item (sample or starting material) entry for the constituent substance."""

    quantity: Annotated[float, Field(ge=0)] | None = Field(...)
    """The amount of the constituent material used to create the sample."""

    unit: str = Field("g")
    """The unit symbol for the value provided in `quantity`, default is mass
    in grams (g) but could also refer to volumes (mL, L, etc.) or moles (mol).
    """

    @field_validator("item")
    @classmethod
    def check_itemhood(cls, v):
        """Check that the reference within the constituent is to an item type."""
        if "type" in (v.value for v in ItemType):
            raise ValueError(f"`type` must be one of {ItemType!r}")

        return v

    @field_validator("item", mode="before")
    @classmethod
    def coerce_reference(cls, v):
        if isinstance(v, BaseModel) and not isinstance(v, (EntryReference, InlineSubstance)):
            # Any other model standing in for a reference (e.g., a full item) is
            # reduced to its fields and re-parsed as a reference below.
            v = dict(v)

        if isinstance(v, dict):
            # The identifying keys are consumed in place, as they always have
            # been: a caller that reuses the dictionary (the item creation
            # routes echo it back in their error messages) sees it without them.
            refcode = v.pop("refcode", None)
            item_id = v.pop("item_id", None)

            if refcode:
                return EntryReference(refcode=refcode, item_id=item_id, **v)
            elif item_id:
                return EntryReference(item_id=item_id, **v)
            else:
                name = v.pop("name", "")
                chemform = v.pop("chemform", None)
                if not name:
                    raise ValueError("Inline substance must have a name!")
                return InlineSubstance(name=name, chemform=chemform)
        return v
