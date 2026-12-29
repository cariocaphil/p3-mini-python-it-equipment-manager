from datetime import UTC, datetime

import pytest
from django.forms.models import model_to_dict
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from equipment.models import Equipment

BORROWER = {"first_name": "Ada", "last_name": "Lovelace"}


def action_url(equipment_id, action):
    return reverse("equipment-action", args=[equipment_id, action])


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
        action_url(available.id, "borrow"),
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
    response = client.put(action_url(borrowed.id, "return"))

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
    response = client.put(action_url(available.id, "borrow"), payload, format="json")

    assert response.status_code == 400
    assert invalid_field in response.data
    assert_unchanged(available)


@pytest.mark.django_db
@pytest.mark.parametrize("action", ["borrow", "return"])
def test_unknown_equipment_is_not_found(client, action):
    response = client.put(action_url(999, action), BORROWER, format="json")

    assert response.status_code == 404


def test_unknown_action_is_not_found(client, available):
    response = client.put(action_url(available.id, "destroy"), BORROWER, format="json")

    assert response.status_code == 404
    assert_unchanged(available)


def test_borrowing_borrowed_equipment_conflicts(client, borrowed):
    response = client.put(action_url(borrowed.id, "borrow"), BORROWER, format="json")

    assert response.status_code == 409
    assert response.data["detail"] == "Ce matériel est déjà emprunté."
    assert_unchanged(borrowed)


def test_returning_available_equipment_conflicts(client, available):
    response = client.put(action_url(available.id, "return"))

    assert response.status_code == 409
    assert response.data["detail"] == "Ce matériel est déjà disponible."
    assert_unchanged(available)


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


@pytest.mark.parametrize("action", ["borrow", "return", "destroy"])
def test_not_found_response_body(client, db, action):
    response = client.put(action_url(999, action), BORROWER, format="json")

    assert response.status_code == 404
    assert response.json() == {"detail": "Non trouvé."}


def test_borrow_conflict_response_body(client, borrowed):
    response = client.put(action_url(borrowed.id, "borrow"), BORROWER, format="json")

    assert response.status_code == 409
    assert response.json() == {"detail": "Ce matériel est déjà emprunté."}


def test_return_conflict_response_body(client, available):
    response = client.put(action_url(available.id, "return"))

    assert response.status_code == 409
    assert response.json() == {"detail": "Ce matériel est déjà disponible."}


def test_return_ignores_the_request_body(client, borrowed):
    response = client.put(
        action_url(borrowed.id, "return"), "{not json", content_type="application/json"
    )

    assert response.status_code == 200
    assert response.data["is_available"] is True


def test_unknown_action_is_rejected_before_the_body_is_read(client, available):
    response = client.put(
        action_url(available.id, "destroy"), "{not json", content_type="application/json"
    )

    assert response.status_code == 404
    assert_unchanged(available)


@pytest.mark.django_db
def test_invalid_names_are_reported_before_unknown_equipment(client):
    response = client.put(action_url(999, "borrow"), {}, format="json")

    assert response.status_code == 400
    assert response.json() == {
        "first_name": ["Ce champ est obligatoire."],
        "last_name": ["Ce champ est obligatoire."],
    }


@pytest.mark.parametrize("method", ["get", "post", "patch", "delete"])
def test_actions_only_accept_put(client, available, method):
    response = getattr(client, method)(action_url(available.id, "borrow"))

    assert response.status_code == 405
    assert_unchanged(available)
