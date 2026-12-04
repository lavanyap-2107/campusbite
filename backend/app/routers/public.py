from datetime import datetime, time, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from app.dependencies import AppError, get_db
from app.models import CanteenSettings, MenuItem, Order, OrderItem, OrderStatus
from app.schemas import (
    CanteenStatusResponse,
    MenuItemResponse,
    OrderCreateRequest,
    OrderResponse,
)

router = APIRouter(tags=["Public"])


def _parse_hhmm(value: str) -> time:
    hour, minute = value.split(":")
    return time(int(hour), int(minute))


def get_or_create_settings(db: Session) -> CanteenSettings:
    settings_row = db.get(CanteenSettings, 1)
    if settings_row is None:
        settings_row = CanteenSettings(
            id=1, opening_time="08:00", closing_time="20:00", is_manually_closed=False
        )
        db.add(settings_row)
        db.commit()
        db.refresh(settings_row)
    return settings_row


def is_canteen_open(settings_row: CanteenSettings, now: time | None = None) -> bool:
    if settings_row.is_manually_closed:
        return False
    current = now or datetime.now().time()
    opens = _parse_hhmm(settings_row.opening_time)
    closes = _parse_hhmm(settings_row.closing_time)
    if opens <= closes:
        return opens <= current <= closes
    # Overnight window (e.g. 20:00 to 02:00)
    return current >= opens or current <= closes


@router.get("/canteen/status", response_model=CanteenStatusResponse)
def get_canteen_status(db: Session = Depends(get_db)):
    settings_row = get_or_create_settings(db)
    return CanteenStatusResponse(
        opening_time=settings_row.opening_time,
        closing_time=settings_row.closing_time,
        is_manually_closed=settings_row.is_manually_closed,
        is_currently_open=is_canteen_open(settings_row),
    )


@router.get("/menu", response_model=list[MenuItemResponse])
def list_menu(
    category: str | None = Query(default=None),
    available_only: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    stmt = select(MenuItem).order_by(MenuItem.category, MenuItem.name)
    if category:
        stmt = stmt.where(MenuItem.category == category)
    if available_only:
        stmt = stmt.where(MenuItem.is_available.is_(True), MenuItem.stock_quantity > 0)
    return db.scalars(stmt).all()


@router.post("/orders", response_model=OrderResponse, status_code=201)
def create_order(payload: OrderCreateRequest, db: Session = Depends(get_db)):
    # Aggregate duplicate menu_item_id entries in the cart before deducting stock.
    qty_by_item: dict[int, int] = {}
    for line in payload.items:
        qty_by_item[line.menu_item_id] = qty_by_item.get(line.menu_item_id, 0) + line.quantity

    # Acquire a SQLite write lock upfront so concurrent checkouts serialize cleanly.
    if db.bind and db.bind.dialect.name == "sqlite":
        db.execute(text("BEGIN IMMEDIATE"))

    try:
        settings_row = db.get(CanteenSettings, 1)
        if settings_row is None:
            settings_row = CanteenSettings(
                id=1, opening_time="08:00", closing_time="20:00", is_manually_closed=False
            )
            db.add(settings_row)
            db.flush()

        if not is_canteen_open(settings_row):
            raise AppError(409, "CANTEEN_CLOSED", "Canteen is currently closed")

        order_items_to_create: list[OrderItem] = []
        total_amount = Decimal("0.00")

        # Process in deterministic ID order to avoid lock contention.
        for item_id in sorted(qty_by_item):
            qty = qty_by_item[item_id]
            menu_item = db.get(MenuItem, item_id)
            if menu_item is None:
                raise AppError(404, "ITEM_NOT_FOUND", f"Menu item {item_id} not found")

            # Atomic conditional update ensures stock never goes negative under concurrency.
            result = db.execute(
                update(MenuItem)
                .where(
                    MenuItem.id == item_id,
                    MenuItem.is_available.is_(True),
                    MenuItem.stock_quantity >= qty,
                )
                .values(stock_quantity=MenuItem.stock_quantity - qty)
            )
            if result.rowcount != 1:
                raise AppError(
                    409,
                    "INSUFFICIENT_STOCK",
                    f"Item '{menu_item.name}' is unavailable or has insufficient stock",
                )

            unit_price = Decimal(menu_item.price).quantize(Decimal("0.01"))
            line_total = (unit_price * qty).quantize(Decimal("0.01"))
            total_amount += line_total

            order_items_to_create.append(
                OrderItem(
                    menu_item_id=item_id,
                    item_name_snapshot=menu_item.name,
                    unit_price_snapshot=unit_price,
                    quantity=qty,
                    line_total=line_total,
                )
            )

        now_utc = datetime.now(timezone.utc)
        order = Order(
            order_number="PENDING",
            customer_name=payload.customer_name,
            status=OrderStatus.PENDING.value,
            total_amount=total_amount,
            payment_status="paid_at_counter",
            created_at=now_utc,
            items=order_items_to_create,
        )
        db.add(order)
        db.flush()

        # Derive unique human-readable order number from the assigned primary key.
        order.order_number = f"CB-{now_utc:%Y%m%d}-{order.id:04d}"
        db.commit()
        db.refresh(order)
        return order
    except Exception:
        db.rollback()
        raise


@router.get("/orders/{order_number}", response_model=OrderResponse)
def get_order_by_number(order_number: str, db: Session = Depends(get_db)):
    order = db.scalar(select(Order).where(Order.order_number == order_number))
    if order is None:
        raise AppError(404, "ORDER_NOT_FOUND", f"Order '{order_number}' not found")
    return order
