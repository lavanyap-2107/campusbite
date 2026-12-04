# CampusBite

A lightweight full-stack campus canteen ordering and kitchen management platform built with **FastAPI**, **SQLAlchemy 2.x**, **SQLite**, and **Vanilla JavaScript (ES Modules)**.

## Features

### Customer (`frontend/index.html`)
- Live canteen open/closed banner with operating hours
- Menu grouped by category with real-time stock limits
- Cart & checkout (`Pay at Counter`) with unique order number generation (`CB-YYYYMMDD-XXXX`)
- Order status tracker (`Pending` → `Preparing` → `Ready` → `Completed`) polling every 5 seconds
- Last order number saved in `localStorage`
- Browser notification + audio chime when an order becomes `Ready` (with on-page alert fallback)

### Operator (`frontend/operator.html`)
- Protected by `X-Operator-Key` (stored in `sessionStorage`)
- Incoming orders queue polling every 5 seconds with status filters and one-click status advancement
- Menu inventory & availability editor (`stock_quantity` and `is_available`)
- Canteen opening/closing hours & manual close toggle

---

## Tech Stack

- **Backend:** Python 3.13, FastAPI, SQLAlchemy 2.x, Pydantic v2, SQLite (WAL mode)
- **Frontend:** HTML5, CSS3, Vanilla JavaScript (ES Modules)
- **Testing:** `pytest`, `httpx`, `pytest-timeout`

---

## Project Structure

```text
campusbite/
├── .gitignore
├── backend/
│   ├── requirements.txt
│   ├── pytest.ini
│   ├── app/
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── dependencies.py
│   │   ├── main.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   ├── seed.py
│   │   └── routers/
│   │       ├── public.py
│   │       └── operator.py
│   └── tests/
│       ├── conftest.py
│       └── test_campusbite.py
└── frontend/
    ├── index.html
    ├── operator.html
    ├── css/
    │   └── styles.css
    └── js/
        ├── config.js
        ├── api.js
        ├── customer.js
        └── operator.js
```

---

## Getting Started

### 1. Backend Setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Seed the database with 8 sample menu items and default canteen hours:

```powershell
.\.venv\Scripts\python.exe -m app.seed
```

Start the FastAPI server:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Frontend Setup

Serve the static frontend on port `5500` (using VS Code Live Server or Python):

```powershell
cd frontend
python -m http.server 5500 --bind 127.0.0.1
```

Open in your browser:
- **Customer:** `http://127.0.0.1:5500/index.html`
- **Operator:** `http://127.0.0.1:5500/operator.html`

> **Default Operator Key:** `campusbite-operator-key` (override via the `OPERATOR_API_KEY` environment variable)

---

## Running Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

Tests use an isolated in-memory SQLite database (`StaticPool`) and cover:
- Successful order creation, item name/price snapshotting, and stock deduction
- Atomic rollback (`409 Conflict`) when any item in a multi-item order has insufficient stock
- Strict order status transition enforcement (`Pending` → `Preparing` → `Ready` → `Completed`)

---

## API Endpoints (`/api/v1`)

| Method | Endpoint | Access | Description |
|---|---|---|---|
| `GET` | `/canteen/status` | Public | Current open/closed status & hours |
| `GET` | `/menu` | Public | List menu items |
| `POST` | `/orders` | Public | Place order & atomically deduct stock |
| `GET` | `/orders/{order_number}` | Public | Track order by order number |
| `GET` | `/operator/orders` | Operator | List orders (optional `?status=` filter) |
| `PATCH` | `/operator/orders/{id}/status` | Operator | Advance order status |
| `POST` | `/operator/menu` | Operator | Add menu item |
| `PUT` | `/operator/menu/{id}` | Operator | Update menu item |
| `PATCH` | `/operator/menu/{id}/inventory` | Operator | Update stock & availability |
| `PUT` | `/operator/canteen/hours` | Operator | Update opening/closing hours & manual close |
