from django.db import models
from apps.account.models import User


class Plan(models.Model):

    class Cycle(models.TextChoices):
        WEEKLY       = "WEEKLY",       "Semanal"
        MONTHLY      = "MONTHLY",      "Mensal"
        QUARTERLY    = "QUARTERLY",    "Trimestral"
        SEMIANNUALLY = "SEMIANNUALLY", "Semestral"
        ANNUALLY     = "ANNUALLY",     "Anual"

    name              = models.CharField(max_length=50, verbose_name="Nome")
    value             = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Valor")
    cycle             = models.CharField(max_length=20, choices=Cycle.choices, default=Cycle.MONTHLY, verbose_name="Ciclo")
    free_period       = models.PositiveIntegerField(default=0, verbose_name="Período Gratuito")
    refund_period     = models.PositiveIntegerField(default=7, verbose_name="Período de Reembolso")
    is_active         = models.BooleanField(default=False, verbose_name="Ativo")
    created_at        = models.DateTimeField(auto_now_add=True, verbose_name="Data de Criação")

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "plano"
        verbose_name_plural = "planos"


class Coupon(models.Model):

    class DiscountType(models.TextChoices):
        FIXED      = "FIXED",      "Fixo"
        PERCENTAGE = "PERCENTAGE", "Porcentagem"

    class Duration(models.TextChoices):
        FIRST_PAYMENT = "FIRST_PAYMENT", "Primeira mensalidade"
        FOREVER       = "FOREVER",       "Todas as mensalidades"

    plans             = models.ManyToManyField("Plan", blank=True, related_name="coupons", verbose_name="Planos")
    affiliate         = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="coupons", verbose_name="Afiliado")
    code              = models.CharField(max_length=20, verbose_name="Código")
    campaign          = models.CharField(max_length=50, verbose_name="Campanha")
    discount          = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Desconto")
    discount_type     = models.CharField(max_length=20, choices=DiscountType.choices, verbose_name="Tipo de Desconto")
    duration          = models.CharField(max_length=20, choices=Duration.choices, verbose_name="Duração")
    maximum_uses      = models.PositiveIntegerField(null=True, blank=True, verbose_name="Máximo de Usos")
    single_use        = models.BooleanField(default=True, verbose_name="Uso Único")
    is_active         = models.BooleanField(default=False, verbose_name="Ativo")
    activation_date   = models.DateField(null=True, blank=True, verbose_name="Data de Ativação")
    deactivation_date = models.DateField(null=True, blank=True, verbose_name="Data de Desativação")
    created_at        = models.DateTimeField(auto_now_add=True, verbose_name="Data de Criação")

    def __str__(self):
        return self.code

    class Meta:
        verbose_name = "cupom"
        verbose_name_plural = "cupons"


class Customer(models.Model):
    user        = models.OneToOneField(User, on_delete=models.CASCADE, related_name="customer", verbose_name="Usuário")
    customer_id = models.CharField(max_length=50, unique=True, verbose_name="Código do Cliente")
    created_at  = models.DateTimeField(auto_now_add=True, verbose_name="Data de Criação")

    def __str__(self):
        return self.customer_id

    class Meta:
        verbose_name = "cliente"
        verbose_name_plural = "clientes"


class Subscription(models.Model):

    class BillingType(models.TextChoices):
        PIX         = "PIX",         "Pix"
        CREDIT_CARD = "CREDIT_CARD", "Cartão de Crédito"

    class RecurringType(models.TextChoices):
        MANUAL    = "MANUAL",    "Manual"
        AUTOMATIC = "AUTOMATIC", "Automática"

    class Status(models.TextChoices):
        ACTIVE   = "ACTIVE",   "Ativa"
        INACTIVE = "INACTIVE", "Inativa"

    plan                        = models.ForeignKey("Plan", on_delete=models.CASCADE, related_name="subscriptions", verbose_name="Plano")
    coupon                      = models.ForeignKey("Coupon", null=True, blank=True, on_delete=models.CASCADE, related_name="subscriptions", verbose_name="Cupom")
    customer                    = models.OneToOneField("Customer", on_delete=models.CASCADE, related_name="subscription", verbose_name="Cliente")
    subscription_id             = models.CharField(max_length=50, unique=True, verbose_name="Código da Assinatura")
    pix_conciliation_identifier = models.CharField(max_length=50, unique=True, null=True, blank=True, verbose_name="Código de Conciliação do Pix Automático")
    pix_authorization_id        = models.CharField(max_length=50, unique=True, null=True, blank=True, verbose_name="Código de Autorização do Pix Automático")
    credit_card_token           = models.CharField(max_length=50, unique=True, null=True, blank=True, verbose_name="Código de Autorização do Cartão de Crédito")
    billing_type                = models.CharField(max_length=20, choices=BillingType.choices, verbose_name="Tipo de Cobrança")
    recurring_type              = models.CharField(max_length=20, choices=RecurringType.choices, verbose_name="Tipo de Recorrência")
    next_due                    = models.DateField(null=True, blank=True, verbose_name="Próximo Vencimento")
    trial_ends_at               = models.DateField(null=True, blank=True, verbose_name="Fim do Período Gratuito")
    status                      = models.CharField(max_length=20, choices=Status.choices, default=Status.INACTIVE, verbose_name="Status")
    created_at                  = models.DateTimeField(auto_now_add=True, verbose_name="Data de Criação")

    def __str__(self):
        return self.subscription_id

    def clean(self):
        super().clean()
        self.pix_conciliation_identifier = (self.pix_conciliation_identifier or "").strip() or None
        self.pix_authorization_id = (self.pix_authorization_id or "").strip() or None
        self.credit_card_token = (self.credit_card_token or "").strip() or None

    def save(self, *args, **kwargs):
        self.pix_conciliation_identifier = (self.pix_conciliation_identifier or "").strip() or None
        self.pix_authorization_id = (self.pix_authorization_id or "").strip() or None
        self.credit_card_token = (self.credit_card_token or "").strip() or None
        super().save(*args, **kwargs)

    class Meta:
        verbose_name = "assinatura"
        verbose_name_plural = "assinaturas"


class SubscriptionHistory(models.Model):

    class BillingType(models.TextChoices):
        PIX         = "PIX",         "Pix"
        CREDIT_CARD = "CREDIT_CARD", "Cartão de Crédito"

    class RecurringType(models.TextChoices):
        MANUAL    = "MANUAL",    "Manual"
        AUTOMATIC = "AUTOMATIC", "Automática"

    class Status(models.TextChoices):
        ACTIVE   = "ACTIVE",   "Ativa"
        INACTIVE = "INACTIVE", "Inativa"

    plan           = models.ForeignKey("Plan", on_delete=models.CASCADE, related_name="subscription_histories", verbose_name="Plano")
    coupon         = models.ForeignKey("Coupon", null=True, blank=True, on_delete=models.CASCADE, related_name="subscription_histories", verbose_name="Cupom")
    subscription   = models.ForeignKey("Subscription", on_delete=models.CASCADE, related_name="histories", verbose_name="Assinatura")
    billing_type   = models.CharField(max_length=20, choices=BillingType.choices, verbose_name="Tipo de Cobrança")
    recurring_type = models.CharField(max_length=20, choices=RecurringType.choices, verbose_name="Tipo de Recorrência")
    status         = models.CharField(max_length=20, choices=Status.choices, verbose_name="Status")
    created_at     = models.DateTimeField(auto_now_add=True, verbose_name="Data de Criação")

    def __str__(self):
        return self.subscription.subscription_id

    class Meta:
        verbose_name = "histórico de assinatura"
        verbose_name_plural = "histórico de assinaturas"


class Payment(models.Model):

    class BillingType(models.TextChoices):
        PIX         = "PIX",         "Pix"
        CREDIT_CARD = "CREDIT_CARD", "Cartão de Crédito"

    class Status(models.TextChoices):
        PENDING   = "PENDING",   "Pendente"
        CONFIRMED = "CONFIRMED", "Confirmado"
        RECEIVED  = "RECEIVED",  "Recebido"
        OVERDUE   = "OVERDUE",   "Vencido"
        REFUNDED  = "REFUNDED",  "Reembolsado"

    customer     = models.ForeignKey("Customer", on_delete=models.CASCADE, related_name="payments", verbose_name="Cliente")
    subscription = models.ForeignKey("Subscription", null=True, blank=True, on_delete=models.SET_NULL, related_name="payments", verbose_name="Assinatura")
    payment_id   = models.CharField(max_length=50, unique=True, verbose_name="Código da Cobrança")
    billing_type = models.CharField(max_length=20, choices=BillingType.choices, verbose_name="Tipo de Cobrança")
    value        = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Valor")
    status       = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, verbose_name="Status da Cobrança")
    paid_at      = models.DateField(null=True, blank=True, verbose_name="Data de Pagamento")
    due_date     = models.DateField(verbose_name="Data de Vencimento")
    created_at   = models.DateTimeField(auto_now_add=True, verbose_name="Data de Criação")

    def __str__(self):
        return self.payment_id

    class Meta:
        verbose_name = "cobrança"
        verbose_name_plural = "cobranças"


class Webhook(models.Model):
    customer     = models.ForeignKey("Customer", null=True, blank=True, on_delete=models.SET_NULL, related_name="webhooks", verbose_name="Cliente")
    subscription = models.ForeignKey("Subscription", null=True, blank=True, on_delete=models.SET_NULL, related_name="webhooks", verbose_name="Assinatura")
    webhook_id   = models.CharField(max_length=50, unique=True, verbose_name="Código do Webhook")
    event        = models.CharField(max_length=50, db_index=True, verbose_name="Evento")
    payload      = models.JSONField(verbose_name="Payload")
    created_at   = models.DateTimeField(auto_now_add=True, verbose_name="Data de Criação")

    def __str__(self):
        return self.webhook_id

    class Meta:
        verbose_name = "webhook"
        verbose_name_plural = "webhooks"
