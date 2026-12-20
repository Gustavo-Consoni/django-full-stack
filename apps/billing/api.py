import json
from uuid import uuid4
from datetime import datetime
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.throttling import ScopedRateThrottle
from django.db.models import Q
from django.core import signing
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.contrib.auth.models import Group
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from apps.account.models import User
from apps.billing.asaas import AsaasCustomer, AsaasPayment
from apps.billing.serializers import SubscriptionCreateSerializer, SubscriptionRenewSerializer
from apps.billing.models import Customer, Subscription, SubscriptionHistory, Payment, Webhook
from apps.billing.utils import activate_subscription, deactivate_subscription, CYCLE_DELTA


class SubscriptionPolling(APIView):

    def get(self, request):
        try:
            data = signing.loads(
                request.query_params.get("token"),
                salt="subscription-polling",
                max_age=3600,
            )
        except signing.BadSignature:
            return Response(status=status.HTTP_400_BAD_REQUEST)

        if (
            Subscription.objects
            .filter(
                customer__customer_id=data["customer_id"],
                status="ACTIVE",
            )
            .exists()
        ):
            return Response({
                "detail": "Assinatura finalizada",
                "detail_type": "success",
            }, status=status.HTTP_200_OK)

        return Response(status=status.HTTP_404_NOT_FOUND)


class SubscriptionCreate(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "subscription_create"

    def post(self, request):
        serializer = SubscriptionCreateSerializer(data=request.data)
        if serializer.is_valid():
            data = serializer.validated_data
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        try:
            asaas_customer = AsaasCustomer().create_customer(
                name=data["full_name"],
                cpf_cnpj=data["cpf"],
                email=data["email"],
                mobile_phone=data["phone_number"],
                postal_code=data["postal_code"],
                address_number=data["address_number"],
            )
        except Exception:
            return Response({
                "detail": "CPF inválido",
                "detail_type": "error",
            }, status=status.HTTP_400_BAD_REQUEST)

        contract_id = uuid4().hex
        first_name, separator, last_name = data["full_name"].partition(" ")

        try:
            user = User.objects.create_user(
                first_name=first_name,
                last_name=last_name,
                email=data["email"],
                password=data["password"],
                cpf=data["cpf"],
                phone_number=data["phone_number"],
                birth_date=data["birth_date"],
                postal_code=asaas_customer["postalCode"],
                state=asaas_customer["state"],
                city=asaas_customer["cityName"],
                neighborhood=asaas_customer["province"],
                street=asaas_customer["address"],
                address_number=asaas_customer["addressNumber"],
            )
        except Exception:
            AsaasCustomer().delete_customer(customer_id=asaas_customer["id"])

            return Response({
                "detail": "Dados de usuário inválidos",
                "detail_type": "error",
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            if data["billing_type"] == "PIX":
                asaas_payment = AsaasPayment().create_pix_authorization(
                    contract_id=contract_id,
                    customer_id=asaas_customer["id"],
                    first_value=data["plan"].value,
                    recurring_value=data["plan"].value,
                    cycle=data["plan"].cycle,
                    due_date=timezone.localdate().isoformat(),
                    description=data["plan"].name,
                    payment_creation_mode="MANUAL",
                    retry_policy="NOT_ALLOWED",
                )

            elif data["billing_type"] == "CREDIT_CARD":
                asaas_payment = AsaasPayment().create_payment(
                    customer_id=asaas_customer["id"],
                    billing_type=data["billing_type"],
                    value=data["plan"].value,
                    due_date=timezone.localdate().isoformat(),
                    description=data["plan"].name,
                    credit_card={
                        "holderName": data["holder_name"],
                        "number": data["number"],
                        "expiryMonth": data["expiry_date"][0],
                        "expiryYear": data["expiry_date"][1],
                        "ccv": data["ccv"],
                    },
                    credit_card_holder_info={
                        "name": data["full_name"],
                        "email": data["email"],
                        "mobilePhone": data["phone_number"],
                        "cpfCnpj": data["cpf"],
                        "postalCode": data["postal_code"],
                        "addressNumber": data["address_number"],
                    },
                )
        except Exception:
            user.delete()
            AsaasCustomer().delete_customer(customer_id=asaas_customer["id"])

            return Response({
                "detail": "Dados de pagamento inválidos",
                "detail_type": "error",
            }, status=status.HTTP_400_BAD_REQUEST)

        customer = Customer.objects.create(
            user=user,
            customer_id=asaas_customer["id"],
        )

        subscription = Subscription.objects.create(
            plan=data["plan"],
            coupon=None,
            customer=customer,
            subscription_id=contract_id,
            pix_conciliation_identifier=asaas_payment["immediateQrCode"]["conciliationIdentifier"] if data["billing_type"] == "PIX" else None,
            pix_authorization_id=asaas_payment["id"] if data["billing_type"] == "PIX" else None,
            credit_card_token=asaas_payment["creditCard"]["creditCardToken"] if data["billing_type"] == "CREDIT_CARD" else None,
            billing_type=data["billing_type"],
            status="ACTIVE" if data["billing_type"] == "CREDIT_CARD" else "INACTIVE",
        )

        group, created = Group.objects.get_or_create(name="Aluno")
        user.groups.add(group)

        if data["billing_type"] == "PIX":
            token = signing.dumps(
                {
                    "customer_id": customer.customer_id,
                },
                salt="subscription-polling",
            )

            return Response({
                "token": token,
                "payload": asaas_payment["payload"],
                "encoded_image": asaas_payment["encodedImage"],
            }, status=status.HTTP_200_OK)

        elif data["billing_type"] == "CREDIT_CARD":
            SubscriptionHistory.objects.create(
                subscription=subscription,
                plan=subscription.plan,
                coupon=subscription.coupon,
                status="ACTIVE",
            )

            return Response({
                "detail": "Assinatura finalizada",
                "detail_type": "success",
            }, status=status.HTTP_200_OK)


class SubscriptionRenew(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "subscription_renew"

    def post(self, request):
        serializer = SubscriptionRenewSerializer(data=request.data)
        if serializer.is_valid():
            data = serializer.validated_data
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        if LinkedAccount.objects.filter(
            member=request.user,
            accepted_at__isnull=False,
            ended_at__isnull=True,
        ).exists():
            return Response({
                "detail": "Você possui um vínculo ativo com outra conta",
                "detail_type": "error",
            }, status=status.HTTP_400_BAD_REQUEST)

        customer = Customer.objects.select_related("subscription").filter(user=request.user).first()
        subscription = getattr(customer, "subscription", None)

        if subscription and subscription.status == "ACTIVE":
            return Response({
                "detail": "Sua assinatura já está ativa",
                "detail_type": "error",
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            if customer:
                asaas_customer = AsaasCustomer().update_customer(
                    customer_id=customer.customer_id,
                    postal_code=data["postal_code"],
                    address_number=data["address_number"],
                )
            else:
                asaas_customer = AsaasCustomer().create_customer(
                    name=request.user.get_full_name(),
                    cpf_cnpj=request.user.cpf,
                    email=request.user.email,
                    mobile_phone=request.user.phone_number,
                    postal_code=data["postal_code"],
                    address_number=data["address_number"],
                )
        except Exception:
            return Response({
                "detail": "CPF inválido",
                "detail_type": "error",
            }, status=status.HTTP_400_BAD_REQUEST)

        contract_id = uuid4().hex

        try:
            if data["billing_type"] == "PIX":
                asaas_payment = AsaasPayment().create_pix_authorization(
                    contract_id=contract_id,
                    customer_id=asaas_customer["id"],
                    first_value=data["plan"].value,
                    recurring_value=data["plan"].value,
                    cycle=data["plan"].cycle,
                    due_date=timezone.localdate().isoformat(),
                    description=data["plan"].name,
                    payment_creation_mode="MANUAL",
                    retry_policy="NOT_ALLOWED",
                )

            elif data["billing_type"] == "CREDIT_CARD":
                asaas_payment = AsaasPayment().create_payment(
                    customer_id=asaas_customer["id"],
                    billing_type=data["billing_type"],
                    value=data["plan"].value,
                    due_date=timezone.localdate().isoformat(),
                    description=data["plan"].name,
                    credit_card={
                        "holderName": data["holder_name"],
                        "number": data["number"],
                        "expiryMonth": data["expiry_date"][0],
                        "expiryYear": data["expiry_date"][1],
                        "ccv": data["ccv"],
                    },
                    credit_card_holder_info={
                        "name": request.user.get_full_name(),
                        "email": request.user.email,
                        "mobilePhone": request.user.phone_number,
                        "cpfCnpj": request.user.cpf,
                        "postalCode": data["postal_code"],
                        "addressNumber": data["address_number"],
                    },
                )
        except Exception:
            if not customer:
                AsaasCustomer().delete_customer(customer_id=asaas_customer["id"])

            return Response({
                "detail": "Dados de pagamento inválidos",
                "detail_type": "error",
            }, status=status.HTTP_400_BAD_REQUEST)

        request.user.postal_code = asaas_customer["postalCode"]
        request.user.state = asaas_customer["state"]
        request.user.city = asaas_customer["cityName"]
        request.user.neighborhood = asaas_customer["province"]
        request.user.street = asaas_customer["address"]
        request.user.address_number = asaas_customer["addressNumber"]
        request.user.save(update_fields=["postal_code", "state", "city", "neighborhood", "street", "address_number"])

        customer, created = Customer.objects.update_or_create(
            user=request.user,
            defaults={
                "customer_id": asaas_customer["id"],
            },
        )

        subscription, created = Subscription.objects.update_or_create(
            customer=customer,
            defaults={
                "plan": data["plan"],
                "coupon": None,
                "subscription_id": contract_id,
                "pix_conciliation_identifier": asaas_payment["immediateQrCode"]["conciliationIdentifier"] if data["billing_type"] == "PIX" else None,
                "pix_authorization_id": asaas_payment["id"] if data["billing_type"] == "PIX" else None,
                "credit_card_token": asaas_payment["creditCard"]["creditCardToken"] if data["billing_type"] == "CREDIT_CARD" else None,
                "billing_type": data["billing_type"],
                "status": "ACTIVE" if data["billing_type"] == "CREDIT_CARD" else "INACTIVE",
            },
        )

        group, created = Group.objects.get_or_create(name="Aluno")
        request.user.groups.add(group)

        if data["billing_type"] == "PIX":
            token = signing.dumps(
                {
                    "customer_id": customer.customer_id,
                },
                salt="subscription-polling",
            )

            return Response({
                "token": token,
                "payload": asaas_payment["payload"],
                "encoded_image": asaas_payment["encodedImage"],
            }, status=status.HTTP_200_OK)

        elif data["billing_type"] == "CREDIT_CARD":
            SubscriptionHistory.objects.create(
                subscription=subscription,
                plan=subscription.plan,
                coupon=subscription.coupon,
                status="ACTIVE",
            )

            return Response({
                "detail": "Assinatura finalizada",
                "detail_type": "success",
            }, status=status.HTTP_200_OK)


class SubscriptionCancel(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            subscription = (
                Subscription.objects
                .select_related("plan")
                .get(customer__user=request.user, status="ACTIVE")
            )
        except Subscription.DoesNotExist:
            return Response({
                "detail": "Nenhuma assinatura ativa encontrada",
                "detail_type": "error",
            }, status=status.HTTP_400_BAD_REQUEST)

        deactivate_subscription(subscription)

        return Response({
            "detail": "Assinatura cancelada",
            "detail_type": "success",
        }, status=status.HTTP_200_OK)


@method_decorator(csrf_exempt, name="dispatch")
class AsaasWebhook(APIView):

    def post(self, request):
        if request.headers.get("asaas-access-token") != settings.ASAAS_ACCESS_TOKEN:
            return Response(status=status.HTTP_200_OK)

        try:
            payload = json.loads(request.body.decode())
            event = payload.get("event")

            with transaction.atomic():
                customer_id = (
                    payload.get("payment", {}).get("customer") or
                    payload.get("subscription", {}).get("customer") or
                    payload.get("authorization", {}).get("customerId") or
                    payload.get("paymentInstruction", {}).get("authorization", {}).get("customerId")
                )
                conciliation_id = (
                    payload.get("payment", {}).get("pixQrCodeId") or
                    payload.get("paymentInstruction", {}).get("conciliationIdentifier")
                )

                filters = Q()
                if customer_id:
                    filters |= Q(customer__customer_id=customer_id)
                if conciliation_id:
                    filters |= Q(pix_conciliation_identifier=conciliation_id)

                subscription = Subscription.objects.filter(filters).first() if filters else None
                if not subscription:
                    customer = Customer.objects.filter(customer_id=customer_id).first()

                webhook, created = Webhook.objects.get_or_create(
                    webhook_id=payload.get("id"),
                    defaults={
                        "subscription": subscription,
                        "customer": subscription.customer if subscription else customer,
                        "event": event,
                        "payload": payload,
                    },
                )
                if not created:
                    return Response(status=status.HTTP_200_OK)

                if event in [
                    "PAYMENT_OVERDUE",
                    "SUBSCRIPTION_INACTIVATED",
                    "PIX_AUTOMATIC_RECURRING_AUTHORIZATION_ACTIVATED", "PIX_AUTOMATIC_RECURRING_AUTHORIZATION_CANCELLED", "PIX_AUTOMATIC_RECURRING_AUTHORIZATION_EXPIRED",
                    "PIX_AUTOMATIC_RECURRING_PAYMENT_INSTRUCTION_REFUSED",
                ]:
                    if event == "PIX_AUTOMATIC_RECURRING_AUTHORIZATION_ACTIVATED":
                        activate_subscription(subscription)
                    else:
                        deactivate_subscription(subscription)

                if event in [
                    "PAYMENT_CREATED", "PAYMENT_CONFIRMED", "PAYMENT_RECEIVED",
                    "PAYMENT_UPDATED", "PAYMENT_OVERDUE", "PAYMENT_REFUNDED",
                ]:
                    data = payload.get("payment")

                    Payment.objects.update_or_create(
                        payment_id=data.get("id"),
                        defaults={
                            "subscription": subscription,
                            "customer": subscription.customer if subscription else customer,
                            "value": data.get("value"),
                            "billing_type": data.get("billingType"),
                            "status": data.get("status"),
                            "paid_at": data.get("clientPaymentDate"),
                            "due_date": data.get("dueDate"),
                        },
                    )

                    if subscription and (
                        event == "PAYMENT_CONFIRMED" and data.get("billingType") == "CREDIT_CARD" or
                        event == "PAYMENT_RECEIVED" and data.get("billingType") == "PIX"
                    ):
                        subscription.next_due = datetime.strptime(data.get("dueDate"), "%Y-%m-%d").date() + CYCLE_DELTA[subscription.plan.cycle]
                        subscription.save()

                elif event == "PAYMENT_DELETED":
                    Payment.objects.filter(payment_id=payload.get("payment").get("id")).delete()
        except Exception as error:
            return Response({"error": str(error)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        return Response(status=status.HTTP_200_OK)
