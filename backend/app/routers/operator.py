from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.dependencies import AppError, get_db, verify_operator_key
from app.models import MenuItem, Order, OrderStatus
from app.routers.public import get_or_create_settings, is_canteen_open
from app.schemas import (
    CanteenSettingsUpdate,
    CanteenStatusResponse,
    InventoryUpdate,
    MenuItemCreate,
    MenuItemResponse,
    MenuItemUpdate,
    OrderResponse,
    OrderStatusUpdate,
)

router = APIRouter(
    prefix="/operator",
    tags=["Operator"],
    dependencies=[Depends(verify_operator_key)],
)

ALLOWED_STATUS_TRANSITIONS: dict[OrderStatus, OrderStatus] = {
    OrderStatus.PENDING: OrderStatus.PREPARING,
    OrderStatus.PREPARING: OrderStatus.READY,
    OrderStatus.READY: OrderStatus.COMPLETED,
}


@router.get("/orders", response_model=list[OrderResponse])
def list_operator_orders(
    status: OrderStatus | None = Query(default=None),
    db: Session = Depends(get_db),
):
    stmt = select(Order).order_by(Order.created_at.desc(), Order.id.desc())
    if status is not None:
        stmt = stmt.where(Order.status == status.value)
    return db.scalars(stmt).all()


@router.patch("/orders/{order_id}/status", response_model=OrderResponse)
def update_order_status(
    order_id: int,
    payload: OrderStatusUpdate,
    db: Session = Depends(get_db),
):
    order = db.get(Order, order_id)
    if order is None:
        raise AppError(404, "ORDER_NOT_FOUND", f"Order {order_id} not found")

    current_status = OrderStatus(order.status)
    expected_next = ALLOWED_STATUS_TRANSITIONS.get(current_status)
    if expected_next != payload.status:
        raise AppError(
            409,
            "INVALID_STATUS_TRANSITION",
            f"Cannot transition order from '{current_status.value}' to '{payload.status.value}'",
        )

    order.status = payload.status.value
    db.commit()
    db.refresh(order)
    return order


@router.post("/menu", response_model=MenuItemResponse, status_code=201)
def create_menu_item(payload: MenuItemCreate, db: Session = Depends(get_db)):
    item = MenuItem(**payload.model_dump())
    db.add(item)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError(409, "DUPLICATE_MENU_ITEM", f"Menu item '{payload.name}' already exists")
    db.refresh(item)
    return item


@router.put("/menu/{item_id}", response_model=MenuItemResponse)
def update_menu_item(item_id: int, payload: MenuItemUpdate, db: Session = Depends(get_db)):
    item = db.get(MenuItem, item_id)
    if item is None:
        raise AppError(404, "ITEM_NOT_FOUND", f"Menu item {item_id} not found")

    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise AppError(400, "EMPTY_UPDATE", "Provide at least one field to update")

    for field, value in updates.items():
        setattr(item, field, value)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError(409, "DUPLICATE_MENU_ITEM", f"Menu item '{item.name}' already exists")
    db.refresh(item)
    return item


@router.patch("/menu/{item_id}/inventory", response_model=MenuItemResponse)
def update_menu_inventory(
    item_id: int,
    payload: InventoryUpdate,
    db: Session = Depends(get_db),
):
    item = db.get(MenuItem, item_id)
    if item is None:
        raise AppError(404, "ITEM_NOT_FOUND", f"Menu item {item_id} not found")

    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise AppError(400, "EMPTY_UPDATE", "Provide stock_quantity or is_available")

    for field, value in updates.items():
        setattr(item, field, value)

    db.commit()
    db.refresh(item)
    return item


@router.put("/canteen/hours", response_model=CanteenStatusResponse)
def update_canteen_hours(
    payload: CanteenSettingsUpdate,
    db: Session = Depends(get_db),
):
    settings_row = get_or_create_settings(db)
    settings_row.opening_time = payload.opening_time
    settings_row.closing_time = payload.closing_time
    settings_row.is_manually_closed = payload.is_manually_closed
    db.commit()
    db.refresh(settings_row)
    return CanteenStatusResponse(
        opening_time=settings_row.opening_time,
        closing_time=settings_row.closing_time,
        is_manually_closed=settings_row.is_manually_closed,
        is_currently_open=is_canteen_open(settings_row),
    )
