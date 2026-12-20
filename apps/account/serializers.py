import re
from rest_framework import serializers
from django.utils import timezone
from apps.account import models


class UserSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(read_only=True)

    class Meta:
        model = models.User
        fields = ["first_name", "last_name", "email", "phone_number", "birth_date"]

    def validate_phone_number(self, value):
        phone_number = re.sub(r"\D", "", value)

        if len(phone_number) != 11 or phone_number[2] != "9":
            raise serializers.ValidationError("Número de telefone inválido")

        return phone_number

    def validate_birth_date(self, value):
        if value.year < 1900:
            raise serializers.ValidationError("O ano de nascimento não pode ser inferior a 1900.")

        today = timezone.localtime().date()
        age = today.year - value.year - ((today.month, today.day) < (value.month, value.day))

        if age < 18:
            raise serializers.ValidationError("Você deve ter pelo menos 18 anos.")

        return value
