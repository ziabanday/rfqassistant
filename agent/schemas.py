# agent/schemas.py
from __future__ import annotations
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator
from datetime import date


class RFQItem(BaseModel):
    sku: str = ""
    name: str
    spec: str = ""
    qty: float = Field(gt=0)
    uom: str


class RFQRequest(BaseModel):
    buyer_org: str = ""
    contact_name: str = ""
    contact_email: str = ""
    items: List[RFQItem]
    delivery_city: str = ""
    delivery_deadline: Optional[date] = None
    incoterm: str = ""
    payment_terms: str = ""
    special_instructions: str = ""
    attachments: List[str] = []


class RFQAttachment(BaseModel):
    name: str
    content_b64: str


class RFQJSON(BaseModel):
    rfq_id: str
    subject: str
    body_plain: str
    body_html: str
    attachments: List[RFQAttachment] = []
    due_date: date
    instructions: List[str] = []
    disclaimer: str = ""
    metadata: dict

    @field_validator("due_date")
    @classmethod
    def due_not_past(cls, v: date):
        if v < date.today():
            raise ValueError("due_date must be today or in the future")
        return v
