from rest_framework import serializers

from .models import BORROWER_NAME_MAX_LENGTH, Equipment


class EquipmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Equipment
        fields = [
            "id",
            "name",
            "category",
            "is_available",
            "borrower_first_name",
            "borrower_last_name",
            "borrowed_at",
            "returned_at",
        ]


class BorrowRequestSerializer(serializers.Serializer):
    first_name = serializers.CharField(
        max_length=BORROWER_NAME_MAX_LENGTH, allow_blank=False, trim_whitespace=True
    )
    last_name = serializers.CharField(
        max_length=BORROWER_NAME_MAX_LENGTH, allow_blank=False, trim_whitespace=True
    )


class ValidationErrorSerializer(serializers.Serializer):
    first_name = serializers.ListField(child=serializers.CharField(), required=False)
    last_name = serializers.ListField(child=serializers.CharField(), required=False)


class DetailErrorSerializer(serializers.Serializer):
    detail = serializers.CharField()
