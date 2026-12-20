import re
import requests
from rest_framework import serializers
from django.utils import timezone
from apps.account.models import User
from apps.billing.models import Plan, Subscription


class CreditCardSerializer(serializers.Serializer):
    holder_name = serializers.CharField(max_length=100, required=False)
    number      = serializers.CharField(max_length=19, required=False)
    expiry_date = serializers.CharField(max_length=5, required=False)
    ccv         = serializers.CharField(max_length=4, required=False)

    def validate_number(self, value):
        number = re.sub(r"[^0-9]", "", value)

        if len(number) not in [15, 16]:
            raise serializers.ValidationError("Número do cartão inválido")

        return number

    def validate_expiry_date(self, value):
        try:
            expiry_date = [number for number in value.split("/")]

            if not (1 <= int(expiry_date[0]) <= 12):
                raise serializers.ValidationError("Mês inválido")

            if not (24 <= int(expiry_date[1]) <= 99):
                raise serializers.ValidationError("Ano inválido")
        except (ValueError, IndexError):
            raise serializers.ValidationError("Data em formato incorreto")

        return expiry_date


class SubscriptionRenewSerializer(CreditCardSerializer):
    plan           = serializers.IntegerField()
    billing_type   = serializers.ChoiceField(choices=Subscription.BillingType.choices)
    postal_code    = serializers.CharField(max_length=9)
    address_number = serializers.CharField(max_length=5)

    def validate_plan(self, value):
        try:
            return Plan.objects.get(id=value, is_active=True)
        except Plan.DoesNotExist:
            raise serializers.ValidationError("Esse plano não existe ou está inativo no momento")

    def validate_postal_code(self, value):
        postal_code = re.sub(r"[^0-9]", "", value)

        if len(postal_code) != 8:
            raise serializers.ValidationError("Número de CEP inválido")

        try:
            response = requests.get(f"https://viacep.com.br/ws/{postal_code}/json/", timeout=5)
            response.raise_for_status()
            data = response.json()
        except requests.RequestException:
            raise serializers.ValidationError("Não foi possível validar o CEP")

        if data.get("erro"):
            raise serializers.ValidationError("Número de CEP inválido")

        return postal_code

    def validate(self, attrs):
        if attrs["billing_type"] == "CREDIT_CARD":
            missing = {
                field: "Este campo é obrigatório"
                for field in ["holder_name", "number", "expiry_date", "ccv"]
                if not attrs.get(field)
            }

            if missing:
                raise serializers.ValidationError(missing)

        return attrs


class SubscriptionCreateSerializer(SubscriptionRenewSerializer):
    full_name    = serializers.CharField(max_length=100)
    email        = serializers.EmailField(max_length=100)
    password     = serializers.CharField(min_length=8, max_length=32)
    cpf          = serializers.CharField(max_length=14)
    phone_number = serializers.CharField(max_length=15)
    birth_date   = serializers.DateField(input_formats=["%Y-%m-%d", "%d/%m/%Y"])

    def validate_email(self, value):
        email = value.lower().strip()

        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError("Este e-mail já está cadastrado, faça login para acessar sua conta")

        return email

    def validate_cpf(self, value):
        cpf = re.sub(r"[^0-9]", "", value)

        if len(cpf) != 11:
            raise serializers.ValidationError("Número de CPF inválido")

        if User.objects.filter(cpf=cpf).exists():
            raise serializers.ValidationError("Este CPF já possui cadastro")

        return cpf

    def validate_phone_number(self, value):
        phone_number = re.sub(r"[^0-9]", "", value)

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
