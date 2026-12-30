from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import APIException, NotFound
from rest_framework.response import Response

from .messages import ALREADY_AVAILABLE, ALREADY_BORROWED
from .models import Equipment
from .serializers import (
    BorrowRequestSerializer,
    DetailErrorSerializer,
    EquipmentSerializer,
    ValidationErrorSerializer,
)
from .services import (
    EquipmentAlreadyAvailableError,
    EquipmentNotFoundError,
    EquipmentService,
    EquipmentUnavailableError,
)


class Conflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "conflict"


class EquipmentListView(generics.ListAPIView):
    queryset = Equipment.objects.all()
    serializer_class = EquipmentSerializer


class EquipmentBorrowView(generics.GenericAPIView):
    queryset = Equipment.objects.all()
    serializer_class = BorrowRequestSerializer
    lookup_url_kwarg = "equipment_id"

    @extend_schema(
        request=BorrowRequestSerializer,
        responses={
            200: EquipmentSerializer,
            400: OpenApiResponse(
                ValidationErrorSerializer, description="Invalid borrower information"
            ),
            404: OpenApiResponse(DetailErrorSerializer, description="Equipment not found"),
            409: OpenApiResponse(
                DetailErrorSerializer, description="Equipment is already borrowed"
            ),
        },
    )
    def put(self, request, equipment_id):
        borrower = BorrowRequestSerializer(data=request.data)
        borrower.is_valid(raise_exception=True)
        try:
            equipment = EquipmentService().borrow_equipment(equipment_id, **borrower.validated_data)
        except EquipmentNotFoundError as exc:
            raise NotFound from exc
        except EquipmentUnavailableError as exc:
            raise Conflict(ALREADY_BORROWED) from exc
        return Response(EquipmentSerializer(equipment).data)


class EquipmentReturnView(generics.GenericAPIView):
    queryset = Equipment.objects.all()
    serializer_class = EquipmentSerializer
    lookup_url_kwarg = "equipment_id"

    @extend_schema(
        request=OpenApiTypes.NONE,
        responses={
            200: EquipmentSerializer,
            404: OpenApiResponse(DetailErrorSerializer, description="Equipment not found"),
            409: OpenApiResponse(
                DetailErrorSerializer, description="Equipment is already available"
            ),
        },
    )
    def put(self, request, equipment_id):
        try:
            equipment = EquipmentService().return_equipment(equipment_id)
        except EquipmentNotFoundError as exc:
            raise NotFound from exc
        except EquipmentAlreadyAvailableError as exc:
            raise Conflict(ALREADY_AVAILABLE) from exc
        return Response(self.get_serializer(equipment).data)
