from django.urls import path
from apps.billing import views, api


urlpatterns = [
    path("assinatura/criar", views.SubscriptionCreate.as_view(), name="subscription_create_template"),
    path("assinatura/renovar", views.SubscriptionRenew.as_view(), name="subscription_renew_template"),
    path("assinatura/finalizada", views.SubscriptionCompleted.as_view(), name="subscription_completed_template"),

    path("api/subscription/polling", api.SubscriptionPolling.as_view(), name="subscription_polling"),
    path("api/subscription/create", api.SubscriptionCreate.as_view(), name="subscription_create"),
    path("api/subscription/renew", api.SubscriptionRenew.as_view(), name="subscription_renew"),
    path("api/subscription/cancel", api.SubscriptionCancel.as_view(), name="subscription_cancel"),
    path("api/asaas/webhook", api.AsaasWebhook.as_view(), name="asaas_webhook"),
]
