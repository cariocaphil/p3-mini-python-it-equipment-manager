from rest_framework import generics, status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from .models import Equipment
from .serializers import BorrowRequestSerializer, EquipmentSerializer
from .services import (
    EquipmentAlreadyAvailableError,
    EquipmentNotFoundError,
    EquipmentService,
    EquipmentUnavailableError,
)

ACTIONS = ("borrow", "return")


class EquipmentListView(generics.ListAPIView):
    queryset = Equipment.objects.all()
    serializer_class = EquipmentSerializer


class EquipmentDetailView(generics.GenericAPIView):
    queryset = Equipment.objects.all()
    serializer_class = EquipmentSerializer

    def put(self, request, equipment_id, action):
        if action not in ACTIONS:
            raise NotFound

        service = EquipmentService()
        try:
            if action == "borrow":
                borrower = BorrowRequestSerializer(data=request.data)
                borrower.is_valid(raise_exception=True)
                equipment = service.borrow_equipment(equipment_id, **borrower.validated_data)
            else:
                equipment = service.return_equipment(equipment_id)
        except EquipmentNotFoundError as exc:
            raise NotFound from exc
        except EquipmentUnavailableError:
            return self._conflict("Ce matériel est déjà emprunté.")
        except EquipmentAlreadyAvailableError:
            return self._conflict("Ce matériel est déjà disponible.")

        return Response(self.get_serializer(equipment).data)

    def _conflict(self, detail):
        return Response({"detail": detail}, status=status.HTTP_409_CONFLICT)
