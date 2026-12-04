from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import OrderStatus


class MenuItemCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    category: str = Field(..., min_length=1, max_length=60)
    price: Decimal = Field(..., gt=0, max_digits=10, decimal_places=2)
    stock_quantity: int = Field(..., ge=0)
    is_available: bool = True

    @field_validator("name", "category")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned


class MenuItemUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    category: Optional[str] = Field(None, min_length=1, max_length=60)
    price: Optional[Decimal] = Field(None, gt=0, max_digits=10, decimal_places=2)
    stock_quantity: Optional[int] = Field(None, ge=0)
    is_available: Optional[bool] = None

    @field_validator("name", "category")
    @classmethod
    def strip_non_empty(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned


class InventoryUpdate(BaseModel):
    stock_quantity: Optional[int] = Field(None, ge=0)
    is_available: Optional[bool] = None


class MenuItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str
    price: Decimal
    stock_quantity: int
    is_available: bool


class OrderItemRequest(BaseModel):
    menu_item_id: int = Field(..., gt=0)
    quantity: int = Field(..., gt=0)


class OrderCreateRequest(BaseModel):
    customer_name: str = Field(..., min_length=1, max_length=100)
    items: list[OrderItemRequest] = Field(..., min_length=1)

    @field_validator("customer_name")
    @classmethod
    def strip_customer_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Customer name cannot be blank")
        return cleaned


class OrderItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    menu_item_id: int
    item_name_snapshot: str
    unit_price_snapshot: Decimal
    quantity: int
    line_total: Decimal


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_number: str
    customer_name: str
    status: OrderStatus
    total_amount: Decimal
    payment_status: str
    created_at: datetime
    items: list[OrderItemResponse]


class OrderStatusUpdate(BaseModel):
    status: OrderStatus


class CanteenStatusResponse(BaseModel):
    opening_time: str
    closing_time: str
    is_manually_closed: bool
    is_currently_open: bool


class CanteenSettingsUpdate(BaseModel):
    opening_time: str = Field(..., pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    closing_time: str = Field(..., pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    is_manually_closed: bool = False
