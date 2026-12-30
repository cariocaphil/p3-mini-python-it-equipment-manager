from enum import StrEnum

from rest_framework import generics, status
from rest_framework.exceptions import APIException, NotFound
from rest_framework.response import Response

from .messages import ALREADY_AVAILABLE, ALREADY_BORROWED
from .models import Equipment
from .serializers import BorrowRequestSerializer, EquipmentSerializer
from .services import (
    EquipmentAlreadyAvailableError,
    EquipmentNotFoundError,
    EquipmentService,
    EquipmentUnavailableError,
)


class EquipmentAction(StrEnum):
    BORROW = "borrow"
    RETURN = "return"


class Conflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "conflict"


class EquipmentListView(generics.ListAPIView):
    queryset = Equipment.objects.all()
    serializer_class = EquipmentSerializer


class EquipmentDetailView(generics.GenericAPIView):
    queryset = Equipment.objects.all()
    serializer_class = EquipmentSerializer

    def put(self, request, equipment_id, action):
        service = EquipmentService()
        try:
            if action == EquipmentAction.BORROW:
                borrower = BorrowRequestSerializer(data=request.data)
                borrower.is_valid(raise_exception=True)
                equipment = service.borrow_equipment(equipment_id, **borrower.validated_data)
            elif action == EquipmentAction.RETURN:
                equipment = service.return_equipment(equipment_id)
            else:
                raise NotFound
        except EquipmentNotFoundError as exc:
            raise NotFound from exc
        except EquipmentUnavailableError as exc:
            raise Conflict(ALREADY_BORROWED) from exc
        except EquipmentAlreadyAvailableError as exc:
            raise Conflict(ALREADY_AVAILABLE) from exc

        return Response(self.get_serializer(equipment).data)
