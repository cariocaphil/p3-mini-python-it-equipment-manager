from django.db import transaction
from django.utils import timezone

from .models import Equipment


class EquipmentNotFoundError(Exception):
    pass


class EquipmentUnavailableError(Exception):
    pass


class EquipmentAlreadyAvailableError(Exception):
    pass


def _save_changes(equipment: Equipment, **changes) -> Equipment:
    for field, value in changes.items():
        setattr(equipment, field, value)
    equipment.save(update_fields=list(changes))
    return equipment


class EquipmentService:
    def find_equipment(self, equipment_id: int) -> Equipment:
        try:
            return Equipment.objects.get(pk=equipment_id)
        except Equipment.DoesNotExist as exc:
            raise EquipmentNotFoundError from exc

    @transaction.atomic
    def borrow_equipment(self, equipment_id: int, first_name: str, last_name: str) -> Equipment:
        equipment = self.find_equipment(equipment_id)
        if not equipment.is_available:
            raise EquipmentUnavailableError

        # returned_at is kept: it records the last return.
        return _save_changes(
            equipment,
            is_available=False,
            borrower_first_name=first_name,
            borrower_last_name=last_name,
            borrowed_at=timezone.now(),
        )

    @transaction.atomic
    def return_equipment(self, equipment_id: int) -> Equipment:
        equipment = self.find_equipment(equipment_id)
        if equipment.is_available:
            raise EquipmentAlreadyAvailableError

        return _save_changes(
            equipment,
            is_available=True,
            borrower_first_name="",
            borrower_last_name="",
            borrowed_at=None,
            returned_at=timezone.now(),
        )
