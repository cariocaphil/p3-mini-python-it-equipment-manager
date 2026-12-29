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

- `GET /api/equipment/`
- `PUT /api/equipment/<id>/borrow/`
- `PUT /api/equipment/<id>/return/`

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
- **`OPTIONS` requests:** `OPTIONS` on the borrow and return URLs returns a 500 error.

## License

This project is distributed under the MIT License.
