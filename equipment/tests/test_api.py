from datetime import UTC, datetime

import pytest
from django.forms.models import model_to_dict
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from equipment.models import Equipment

BORROWER = {"first_name": "Ada", "last_name": "Lovelace"}


def borrow_url(equipment_id):
    return reverse("equipment-borrow", args=[equipment_id])


def return_url(equipment_id):
    return reverse("equipment-return", args=[equipment_id])


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def available(db):
    return Equipment.objects.create(name="Laptop", category="Computer")


@pytest.fixture
def borrowed(db):
    return Equipment.objects.create(
        name="Screen",
        category="Display",
        is_available=False,
        borrower_first_name="Grace",
        borrower_last_name="Hopper",
        borrowed_at=timezone.now(),
    )


def assert_unchanged(equipment):
    before = model_to_dict(equipment)
    equipment.refresh_from_db()
    assert model_to_dict(equipment) == before


def test_borrow_returns_updated_equipment_with_trimmed_names(client, available):
    response = client.put(
        borrow_url(available.id),
        {"first_name": "  Ada ", "last_name": " Lovelace  "},
        format="json",
    )

    assert response.status_code == 200
    assert response.data["id"] == available.id
    assert response.data["is_available"] is False
    assert response.data["borrower_first_name"] == "Ada"
    assert response.data["borrower_last_name"] == "Lovelace"
    assert response.data["borrowed_at"] is not None
    available.refresh_from_db()
    assert available.is_available is False


def test_return_returns_updated_equipment(client, borrowed):
    response = client.put(return_url(borrowed.id))

    assert response.status_code == 200
    assert response.data["is_available"] is True
    assert response.data["borrower_first_name"] == ""
    assert response.data["borrower_last_name"] == ""
    assert response.data["borrowed_at"] is None
    assert response.data["returned_at"] is not None
    borrowed.refresh_from_db()
    assert borrowed.is_available is True


@pytest.mark.parametrize(
    ("payload", "invalid_field"),
    [
        ({}, "first_name"),
        ({"first_name": "Ada"}, "last_name"),
        ({"first_name": "   ", "last_name": "Lovelace"}, "first_name"),
        ({"first_name": "Ada", "last_name": ""}, "last_name"),
        ({"first_name": "a" * 81, "last_name": "Lovelace"}, "first_name"),
    ],
)
def test_borrow_with_invalid_names_is_rejected(client, available, payload, invalid_field):
    response = client.put(borrow_url(available.id), payload, format="json")

    assert response.status_code == 400
    assert invalid_field in response.data
    assert_unchanged(available)


@pytest.mark.django_db
def test_unknown_equipment_borrow_is_not_found(client):
    response = client.put(borrow_url(999), BORROWER, format="json")

    assert response.status_code == 404


@pytest.mark.django_db
def test_unknown_equipment_return_is_not_found(client):
    response = client.put(return_url(999))

    assert response.status_code == 404


def test_unsupported_action_url_is_not_found(client, available):
    response = client.put(f"/api/equipment/{available.id}/destroy/", BORROWER, format="json")

    assert response.status_code == 404
    assert_unchanged(available)


def test_borrowing_borrowed_equipment_conflicts(client, borrowed):
    response = client.put(borrow_url(borrowed.id), BORROWER, format="json")

    assert response.status_code == 409
    assert response.data["detail"] == "Ce matériel est déjà emprunté."
    assert_unchanged(borrowed)


def test_returning_available_equipment_conflicts(client, available):
    response = client.put(return_url(available.id))

    assert response.status_code == 409
    assert response.data["detail"] == "Ce matériel est déjà disponible."
    assert_unchanged(available)


@pytest.mark.django_db
def test_list_on_empty_inventory_returns_empty_array(client):
    response = client.get(reverse("equipment-list"))

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.django_db
def test_list_returns_every_field_ordered_by_category_then_name(client):
    screen = Equipment.objects.create(name="Screen", category="Display")
    laptop_b = Equipment.objects.create(
        name="Laptop B",
        category="Computer",
        is_available=False,
        borrower_first_name="Grace",
        borrower_last_name="Hopper",
        borrowed_at=datetime(2026, 1, 15, 10, 30, tzinfo=UTC),
        returned_at=datetime(2026, 1, 10, 8, 0, tzinfo=UTC),
    )
    laptop_a = Equipment.objects.create(name="Laptop A", category="Computer")
    never_lent = {
        "is_available": True,
        "borrower_first_name": "",
        "borrower_last_name": "",
        "borrowed_at": None,
        "returned_at": None,
    }

    response = client.get(reverse("equipment-list"))

    assert response.status_code == 200
    assert response.json() == [
        {"id": laptop_a.id, "name": "Laptop A", "category": "Computer", **never_lent},
        {
            "id": laptop_b.id,
            "name": "Laptop B",
            "category": "Computer",
            "is_available": False,
            "borrower_first_name": "Grace",
            "borrower_last_name": "Hopper",
            "borrowed_at": "2026-01-15T11:30:00+01:00",
            "returned_at": "2026-01-10T09:00:00+01:00",
        },
        {"id": screen.id, "name": "Screen", "category": "Display", **never_lent},
    ]


def test_home_page_serves_the_web_interface(client):
    response = client.get("/")

    assert response.status_code == 200
    assert b'id="borrow-form"' in response.content


@pytest.mark.django_db
def test_not_found_response_body(client):
    borrow = client.put(borrow_url(999), BORROWER, format="json")
    returned = client.put(return_url(999))

    assert borrow.status_code == 404
    assert borrow.json() == {"detail": "Non trouvé."}
    assert returned.status_code == 404
    assert returned.json() == {"detail": "Non trouvé."}


def test_borrow_conflict_response_body(client, borrowed):
    response = client.put(borrow_url(borrowed.id), BORROWER, format="json")

    assert response.status_code == 409
    assert response.json() == {"detail": "Ce matériel est déjà emprunté."}


def test_return_conflict_response_body(client, available):
    response = client.put(return_url(available.id))

    assert response.status_code == 409
    assert response.json() == {"detail": "Ce matériel est déjà disponible."}


def test_return_ignores_the_request_body(client, borrowed):
    response = client.put(return_url(borrowed.id), "{not json", content_type="application/json")

    assert response.status_code == 200
    assert response.data["is_available"] is True


@pytest.mark.django_db
def test_invalid_names_are_reported_before_unknown_equipment(client):
    response = client.put(borrow_url(999), {}, format="json")

    assert response.status_code == 400
    assert response.json() == {
        "first_name": ["Ce champ est obligatoire."],
        "last_name": ["Ce champ est obligatoire."],
    }


@pytest.mark.parametrize("method", ["get", "post", "patch", "delete"])
def test_actions_only_accept_put(client, available, method):
    borrow = getattr(client, method)(borrow_url(available.id))
    returned = getattr(client, method)(return_url(available.id))

    assert borrow.status_code == 405
    assert returned.status_code == 405
    assert_unchanged(available)


@pytest.mark.parametrize("url_for", [borrow_url, return_url])
def test_options_on_action_url_succeeds(client, available, url_for):
    response = client.options(url_for(available.id))

    assert response.status_code == 200


def test_schema_documents_the_equipment_api(client):
    schema = client.get("/schema/", {"format": "json"}).json()
    paths = schema["paths"]
    borrow = paths["/api/equipment/{equipment_id}/borrow/"]["put"]
    returned = paths["/api/equipment/{equipment_id}/return/"]["put"]
    borrow_schema = borrow["requestBody"]["content"]["application/json"]["schema"]

    assert client.get("/schema/", {"format": "json"}).status_code == 200
    assert "/api/equipment/" in paths
    assert set(borrow["responses"]) >= {"200", "400", "404", "409"}
    assert set(returned["responses"]) >= {"200", "404", "409"}
    assert "requestBody" not in returned
    assert borrow["requestBody"]["required"] is True
    assert borrow_schema == {"$ref": "#/components/schemas/BorrowRequest"}
    assert set(schema["components"]["schemas"]["BorrowRequest"]["required"]) == {
        "first_name",
        "last_name",
    }

