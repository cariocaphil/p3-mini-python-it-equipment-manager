import pytest
from django.db import connection
from django.db.models.signals import post_save
from django.forms.models import model_to_dict
from django.utils import timezone

from equipment.models import Equipment
from equipment.services import (
    EquipmentAlreadyAvailableError,
    EquipmentNotFoundError,
    EquipmentService,
    EquipmentUnavailableError,
)


@pytest.mark.django_db
def test_borrow_equipment_updates_borrower_details():
    equipment = Equipment.objects.create(name="Laptop", category="Computer")

    borrowed = EquipmentService().borrow_equipment(equipment.id, "Ada", "Lovelace")

    assert borrowed.is_available is False
    assert borrowed.borrower_first_name == "Ada"
    assert borrowed.borrower_last_name == "Lovelace"
    assert borrowed.borrowed_at is not None


@pytest.mark.django_db
def test_borrowing_unavailable_equipment_fails():
    equipment = Equipment.objects.create(name="Laptop", category="Computer", is_available=False)

    with pytest.raises(EquipmentUnavailableError):
        EquipmentService().borrow_equipment(equipment.id, "Ada", "Lovelace")


@pytest.mark.django_db
def test_return_equipment_clears_borrower_details():
    equipment = Equipment.objects.create(
        name="Laptop",
        category="Computer",
        is_available=False,
        borrower_first_name="Ada",
        borrower_last_name="Lovelace",
    )

    returned = EquipmentService().return_equipment(equipment.id)

    assert returned.is_available is True
    assert returned.borrower_first_name == ""
    assert returned.borrower_last_name == ""
    assert returned.returned_at is not None


@pytest.mark.django_db
def test_returning_available_equipment_fails():
    equipment = Equipment.objects.create(name="Laptop", category="Computer")

    with pytest.raises(EquipmentAlreadyAvailableError):
        EquipmentService().return_equipment(equipment.id)


@pytest.mark.django_db
def test_borrowing_unknown_equipment_fails():
    with pytest.raises(EquipmentNotFoundError):
        EquipmentService().borrow_equipment(999, "Ada", "Lovelace")


@pytest.mark.django_db
def test_returning_unknown_equipment_fails():
    with pytest.raises(EquipmentNotFoundError):
        EquipmentService().return_equipment(999)


@pytest.mark.django_db
def test_borrow_is_persisted_and_keeps_last_return_date():
    last_return = timezone.now()
    equipment = Equipment.objects.create(
        name="Laptop", category="Computer", returned_at=last_return
    )

    before = timezone.now()
    EquipmentService().borrow_equipment(equipment.id, "Ada", "Lovelace")

    equipment.refresh_from_db()
    assert equipment.is_available is False
    assert equipment.borrower_first_name == "Ada"
    assert equipment.borrower_last_name == "Lovelace"
    assert before <= equipment.borrowed_at <= timezone.now()
    assert equipment.returned_at == last_return


@pytest.mark.django_db
def test_return_is_persisted_and_clears_borrow_date():
    equipment = Equipment.objects.create(
        name="Laptop",
        category="Computer",
        is_available=False,
        borrower_first_name="Ada",
        borrower_last_name="Lovelace",
        borrowed_at=timezone.now(),
    )

    before = timezone.now()
    EquipmentService().return_equipment(equipment.id)

    equipment.refresh_from_db()
    assert equipment.is_available is True
    assert equipment.borrower_first_name == ""
    assert equipment.borrower_last_name == ""
    assert equipment.borrowed_at is None
    assert before <= equipment.returned_at <= timezone.now()


@pytest.mark.django_db
def test_refused_borrow_leaves_equipment_unchanged():
    equipment = Equipment.objects.create(
        name="Laptop",
        category="Computer",
        is_available=False,
        borrower_first_name="Ada",
        borrower_last_name="Lovelace",
        borrowed_at=timezone.now(),
    )
    before = model_to_dict(equipment)

    with pytest.raises(EquipmentUnavailableError):
        EquipmentService().borrow_equipment(equipment.id, "Grace", "Hopper")

    equipment.refresh_from_db()
    assert model_to_dict(equipment) == before


@pytest.mark.django_db
def test_refused_return_leaves_equipment_unchanged():
    equipment = Equipment.objects.create(
        name="Laptop", category="Computer", returned_at=timezone.now()
    )
    before = model_to_dict(equipment)

    with pytest.raises(EquipmentAlreadyAvailableError):
        EquipmentService().return_equipment(equipment.id)

    equipment.refresh_from_db()
    assert model_to_dict(equipment) == before


@pytest.fixture
def saves():
    """Record, for each equipment save, the fields written and whether a transaction was open."""
    recorded = []

    def record(sender, update_fields, **kwargs):
        recorded.append((set(update_fields or ()), connection.in_atomic_block))

    post_save.connect(record, sender=Equipment)
    yield recorded
    post_save.disconnect(record, sender=Equipment)


# transaction=True: without it, the test itself would open a transaction.
@pytest.mark.django_db(transaction=True)
def test_borrow_saves_only_lending_fields_inside_a_transaction(saves):
    equipment = Equipment.objects.create(name="Laptop", category="Computer")
    saves.clear()

    EquipmentService().borrow_equipment(equipment.id, "Ada", "Lovelace")

    fields = {"is_available", "borrower_first_name", "borrower_last_name", "borrowed_at"}
    assert saves == [(fields, True)]


@pytest.mark.django_db(transaction=True)
def test_return_saves_only_lending_fields_inside_a_transaction(saves):
    equipment = Equipment.objects.create(name="Laptop", category="Computer", is_available=False)
    saves.clear()

    EquipmentService().return_equipment(equipment.id)

    fields = {
        "is_available",
        "borrower_first_name",
        "borrower_last_name",
        "borrowed_at",
        "returned_at",
    }
    assert saves == [(fields, True)]
