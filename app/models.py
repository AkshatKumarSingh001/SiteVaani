"""Pydantic models for SiteVaani REST API and NLU responses."""

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


class SiteOut(BaseModel):
    id: int
    name: str
    is_default: bool = False


class WorkerOut(BaseModel):
    id: int
    site_id: int
    name: str
    role: str
    daily_rate: int


class WorkerSummaryOut(BaseModel):
    id: int
    site_id: int
    site_name: str
    name: str
    role: str
    daily_rate: int
    days_worked: float
    gross_earned: float
    total_kharchi: float
    net_payable: float
    week_start: str
    week_end: str


class TodayEntryOut(BaseModel):
    id: int
    entry_type: Literal["attendance", "kharchi", "materials"]
    site_id: int
    title: str
    subtitle: str
    amount_or_qty: str
    badge: str
    entry_date: str
    created_at: str
    raw: dict[str, Any] = Field(default_factory=dict)


class EditEntryRequest(BaseModel):
    days: Optional[float] = Field(default=None, gt=0, le=5)
    headcount: Optional[int] = Field(default=None, ge=1, le=200)
    daily_rate: Optional[int] = Field(default=None, ge=1, le=100000)
    amount: Optional[int] = Field(default=None, ge=0, le=1000000)
    quantity: Optional[float] = Field(default=None, gt=0, le=1000000)
    unit: Optional[str] = Field(default=None, min_length=1, max_length=32)
    material_name: Optional[str] = Field(default=None, min_length=1, max_length=80)


class EditWorkerRequest(BaseModel):
    daily_rate: int = Field(..., ge=1, le=100000)


class StockTotalOut(BaseModel):
    material_name: str
    unit: str
    total_quantity: float


class StockDeliveryOut(BaseModel):
    id: int
    material_name: str
    quantity: float
    unit: str
    entry_date: str
    created_at: str


class VoiceRequest(BaseModel):
    transcript: str = Field(..., min_length=1, max_length=1000)
    active_site_id: Optional[int] = None
    session_id: str = "default"


class VoiceActionOut(BaseModel):
    type: str
    summary: str
    data: dict[str, Any] = Field(default_factory=dict)


class VoiceResponse(BaseModel):
    status: Literal[
        "committed",
        "corrected",
        "undone",
        "cancelled",
        "needs_clarification",
        "needs_confirmation",
        "query_result",
        "unrecognized",
    ]
    spoken_reply: str
    site_id: int
    site_name: str
    engine_mode: str
    actions: list[VoiceActionOut] = Field(default_factory=list)
    options: list[str] = Field(default_factory=list)
    hisaab: Optional[dict[str, Any]] = None
