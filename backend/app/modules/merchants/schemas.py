"""Pydantic schemas for merchant profile."""

from pydantic import BaseModel


class MerchantProfileOut(BaseModel):
    """Merchant profile view."""

    id: str
    name: str
    segment: str
    language: str
    erased: bool
