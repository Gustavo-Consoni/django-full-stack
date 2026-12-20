import json
from celery import shared_task
from pywebpush import webpush, WebPushException
from django.conf import settings
from django.templatetags.static import static
from apps.notification.models import WebpushSubscription


@shared_task
def notify_user(user_id, title, body, url="/entrar"):
    data = json.dumps({
        "icon": static("images/logo/descolada-com-fundo-192x192.png"),
        "badge": static("images/logo/colada-sem-fundo-192x192.png"),
        "title": title,
        "body": body,
        "data": {
            "url": url,
        },
    })

    for webpush_subscription in WebpushSubscription.objects.filter(user_id=user_id):
        try:
            webpush(
                subscription_info=webpush_subscription.as_dict(),
                data=data,
                vapid_private_key=settings.VAPID_PRIVATE_KEY,
                vapid_claims={
                    "sub": f"mailto:{settings.VAPID_EMAIL}",
                },
                ttl=86400,
                timeout=10,
            )
        except WebPushException as error:
            if error.response is not None and error.response.status_code in (404, 410):
                webpush_subscription.delete()
            else:
                print(f"Erro ao enviar push: {error}")
        except Exception as error:
            print(f"Erro ao enviar push: {error}")
