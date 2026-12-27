"""Pydantic schemas: request and response formats of the API."""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

Role = Literal["admin", "storekeeper", "leader", "member"]
KitStatus = Literal["ready", "issued", "incomplete", "service"]
ModuleStatus = Literal["ok", "faulty", "lost"]
DiscrepancyKind = Literal["missing", "damaged"]


class ReadModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int


# --- Users ---
class UserCreate(BaseModel):
    full_name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    role: Role
    locale: Literal["uk", "en"] = "uk"


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    role: Role | None = None
    locale: Literal["uk", "en"] | None = None


class UserRead(ReadModel, UserCreate):
    created_at: datetime


# --- Expeditions ---
class ExpeditionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    region: str = Field(min_length=1, max_length=120)
    start_date: date
    end_date: date
    leader_id: int


class ExpeditionUpdate(BaseModel):
    name: str | None = None
    region: str | None = None
    start_date: date | None = None
    end_date: date | None = None


class ExpeditionRead(ReadModel, ExpeditionCreate):
    pass


# --- Kits ---
class KitCreate(BaseModel):
    code: str = Field(min_length=1, max_length=30)
    name: str = Field(min_length=1, max_length=120)
    status: KitStatus = "ready"


class KitUpdate(BaseModel):
    name: str | None = None
    status: KitStatus | None = None


class KitRead(ReadModel, KitCreate):
    pass


# --- Modules ---
class ModuleCreate(BaseModel):
    kit_id: int
    nfc_uid: str = Field(min_length=4, max_length=40)
    module_type: str = Field(min_length=1, max_length=40)
    serial_number: str = Field(min_length=1, max_length=60)
    status: ModuleStatus = "ok"


class ModuleUpdate(BaseModel):
    kit_id: int | None = None
    status: ModuleStatus | None = None


class ModuleRead(ReadModel, ModuleCreate):
    pass


# --- Checkouts ---
class CheckoutCreate(BaseModel):
    kit_id: int
    expedition_id: int
    user_id: int


class CheckoutUpdate(BaseModel):
    returned_at: datetime | None = None


class CheckoutRead(ReadModel, CheckoutCreate):
    issued_at: datetime
    returned_at: datetime | None


# --- Discrepancies ---
class DiscrepancyCreate(BaseModel):
    checkout_id: int
    module_id: int
    kind: DiscrepancyKind
    note: str = Field(default="", max_length=255)


class DiscrepancyUpdate(BaseModel):
    note: str | None = Field(default=None, max_length=255)
    resolved: bool | None = None


class DiscrepancyRead(ReadModel, DiscrepancyCreate):
    resolved: bool


# --- Sensor readings (sent by the IoT client) ---
class SensorReadingCreate(BaseModel):
    kit_id: int
    temperature_c: float = Field(ge=-60, le=100)
    modules_present: int = Field(ge=0)


class SensorReadingUpdate(BaseModel):
    pass


class SensorReadingRead(ReadModel, SensorReadingCreate):
    recorded_at: datetime


# --- Business logic (Lab 3) ---
class IssueRequest(BaseModel):
    kit_id: int
    expedition_id: int
    user_id: int


class ReturnRequest(BaseModel):
    scanned_uids: list[str] = Field(max_length=200)
    case_temperature_c: float = Field(ge=-60, le=100)


class ReturnResult(BaseModel):
    checkout_id: int
    kit_code: str
    expected_count: int
    returned_count: int
    completeness_percent: float
    missing_modules: list[str]
    unknown_uids: list[str]
    temperature_allowed: bool
    kit_status: KitStatus
    explanation: str
    returned_at_local: str


# --- Administration (Lab 3) ---
TimeZone = Literal["Europe/Kyiv", "UTC", "Europe/London", "America/New_York"]


class SettingsUpdate(BaseModel):
    min_case_temperature_c: float | None = Field(default=None, ge=-60, le=100)
    max_case_temperature_c: float | None = Field(default=None, ge=-60, le=100)
    default_locale: Literal["uk", "en"] | None = None
    units: Literal["metric", "imperial"] | None = None
    time_zone: TimeZone | None = None


class RoleUpdate(BaseModel):
    role: Role
