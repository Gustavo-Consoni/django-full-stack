from datetime import timedelta
from django.utils import timezone
from dateutil.relativedelta import relativedelta
from apps.billing.asaas import AsaasPayment
from apps.billing.models import SubscriptionHistory, Payment


CYCLE_DELTA = {
    "WEEKLY": relativedelta(weeks=1),
    "MONTHLY": relativedelta(months=1),
    "QUARTERLY": relativedelta(months=3),
    "SEMIANNUALLY": relativedelta(months=6),
    "ANNUALLY": relativedelta(years=1),
}


def has_active_access(user):
    if (
        user.is_superuser or
        user.is_staff or
        user.groups.filter(name__in=["Administrador", "Influencer"]).exists()
    ):
        return True

    last_payment = (
        Payment.objects
        .filter(
            subscription__customer__user=user,
            status__in=["CONFIRMED", "RECEIVED"],
        )
        .select_related("subscription__plan")
        .order_by("-due_date")
        .first()
    )

    return (
        last_payment is not None and
        last_payment.due_date + CYCLE_DELTA[last_payment.subscription.plan.cycle] >= timezone.localdate()
    )


def activate_subscription(subscription):
    user = subscription.customer.user
    user.is_active = True
    user.save()

    subscription.status = "ACTIVE"
    subscription.save()

    SubscriptionHistory.objects.create(
        subscription=subscription,
        plan=subscription.plan,
        status="ACTIVE",
    )


def deactivate_subscription(subscription):
    for payment in Payment.objects.filter(subscription=subscription, status="PENDING"):
        try:
            AsaasPayment().delete_payment(payment_id=payment.payment_id)
        except Exception:
            pass

    first_payment = Payment.objects.filter(subscription=subscription).order_by("created_at").first()
    if (
        first_payment and
        first_payment.status in ["CONFIRMED", "RECEIVED"] and
        first_payment.paid_at and
        first_payment.paid_at >= timezone.localdate() - timedelta(days=subscription.plan.refund_period)
    ):
        try:
            AsaasPayment().refund_payment(payment_id=first_payment.payment_id)
        except Exception:
            pass

    if subscription.billing_type == "PIX":
        try:
            AsaasPayment().delete_pix_authorization(pix_authorization_id=subscription.pix_authorization_id)
        except Exception:
            pass

    subscription.pix_authorization_id = None
    subscription.pix_conciliation_identifier = None
    subscription.credit_card_token = None
    subscription.status = "INACTIVE"
    subscription.next_due = None
    subscription.save()

    SubscriptionHistory.objects.create(
        subscription=subscription,
        plan=subscription.plan,
        status="INACTIVE",
    )
