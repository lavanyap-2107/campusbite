from decimal import Decimal

from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.models import CanteenSettings, MenuItem

SAMPLE_MENU_ITEMS = [
    {
        "name": "Veg Cheese Sandwich",
        "category": "Snacks",
        "price": Decimal("65.00"),
        "stock_quantity": 25,
        "is_available": True,
    },
    {
        "name": "Masala Dosa",
        "category": "Breakfast",
        "price": Decimal("70.00"),
        "stock_quantity": 20,
        "is_available": True,
    },
    {
        "name": "Paneer Roll",
        "category": "Snacks",
        "price": Decimal("90.00"),
        "stock_quantity": 18,
        "is_available": True,
    },
    {
        "name": "Veg Fried Rice",
        "category": "Meals",
        "price": Decimal("110.00"),
        "stock_quantity": 15,
        "is_available": True,
    },
    {
        "name": "Chole Bhature",
        "category": "Meals",
        "price": Decimal("120.00"),
        "stock_quantity": 12,
        "is_available": True,
    },
    {
        "name": "Cold Coffee",
        "category": "Beverages",
        "price": Decimal("55.00"),
        "stock_quantity": 30,
        "is_available": True,
    },
    {
        "name": "Masala Chai",
        "category": "Beverages",
        "price": Decimal("20.00"),
        "stock_quantity": 50,
        "is_available": True,
    },
    {
        "name": "Chocolate Brownie",
        "category": "Desserts",
        "price": Decimal("60.00"),
        "stock_quantity": 15,
        "is_available": True,
    },
]


def seed() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        if db.get(CanteenSettings, 1) is None:
            db.add(
                CanteenSettings(
                    id=1,
                    opening_time="08:00",
                    closing_time="20:00",
                    is_manually_closed=False,
                )
            )

        existing_names = set(db.scalars(select(MenuItem.name)).all())
        added = 0
        for item_data in SAMPLE_MENU_ITEMS:
            if item_data["name"] not in existing_names:
                db.add(MenuItem(**item_data))
                added += 1

        db.commit()
        print(f"Seed complete: {added} menu items added, default canteen settings ensured.")


if __name__ == "__main__":
    seed()
