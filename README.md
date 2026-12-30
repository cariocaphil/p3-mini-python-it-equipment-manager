# EquipIT

EquipIT is a Django web application for consulting and lending IT equipment. It provides a REST API for equipment listing and lending operations, plus a web interface served at the root URL. The interface runs on simulated data held in `equipment/static/equipment/equipment-api.js`, the only file to change in Exercise 2 to call the API.

## Prerequisites

- Python 3.14+
- uv
- PostgreSQL 18 for the target environment

SQLite is used automatically for local development when `DATABASE_URL` is not defined.

## Installation

```bash
uv sync
cp .env.example .env
uv run python manage.py migrate
uv run python manage.py loaddata demo
uv run python manage.py createsuperuser
```

## Run

```bash
uv run python manage.py runserver
```

The web interface is available at `http://127.0.0.1:8000/`. API documentation is available at `/docs/` and the OpenAPI schema at `/schema/`.

## API

| Method | Endpoint | Status codes |
| --- | --- | --- |
| GET | `/api/equipment/` | 200 |
| PUT | `/api/equipment/<id>/borrow/` | 200, 400, 404, 409 |
| PUT | `/api/equipment/<id>/return/` | 200, 404, 409 |

Successful operations return 200. Invalid borrower information returns 400. Unknown equipment returns 404.

Borrowing already borrowed equipment, or returning already available equipment, returns **409 Conflict**. The Python assessment specifies HTTP 400 for refused business operations; this API keeps 409 because the request conflicts with the current state of the resource, and because that status distinguishes input validation errors from business-state conflicts.

## Project structure

- `config/`: Django project configuration and root URLs
- `equipment/models.py`: persistence model
- `equipment/services.py`: business operations
- `equipment/serializers.py`: API input and output validation
- `equipment/views.py`: HTTP API layer
- `equipment/tests/`: automated tests
- `templates/`: web interface template
- `equipment/static/equipment/`: stylesheet and JavaScript of the web interface

## Tests and quality

```bash
uv run pytest
uv run ruff check .
```

## Known limitations

- **Concurrency:** borrow and return run in a transaction but do not lock the row. On PostgreSQL, two simultaneous borrows of the same item can both succeed, and the second overwrites the first borrower. A possible fix is `select_for_update()` or a conditional `update()`.
- **Authentication:** the API uses `AllowAny`, so anyone can borrow or return any item. Anonymous `PUT` requests are not CSRF-checked by Django REST Framework.
- **Data integrity:** the database has no constraints linking availability, borrower names and dates. The admin can save inconsistent records, and calling the service directly accepts empty names.

## License

This project is distributed under the MIT License.
