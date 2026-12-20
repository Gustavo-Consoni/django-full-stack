from django.views import View
from django.shortcuts import render
from django.contrib.auth.mixins import LoginRequiredMixin
from apps.billing.models import Plan


class SubscriptionCreate(View):

    def get(self, request):
        plans = Plan.objects.filter(is_active=True).only("id", "name", "value", "cycle").order_by("cycle", "value", "id")

        cycles = {label.lower(): value for value, label in Plan.Cycle.choices}
        plan_name = request.GET.get("plano", "").strip().lower()
        plan_cycle = cycles.get(request.GET.get("ciclo", "").strip().lower())

        selected_plan_id = next(
            (plan.id for plan in plans if plan.name.lower() == plan_name and plan.cycle == plan_cycle),
            None,
        )

        return render(request, "pages/billing/subscription_create.html", {
            "plans": [
                {
                    "id": plan.id,
                    "name": f"{plan.name} - R$ {str(plan.value).replace('.', ',')} / {plan.get_cycle_display()}",
                }
                for plan in plans
            ],
            "selected_plan_id": selected_plan_id,
        })


class SubscriptionRenew(LoginRequiredMixin, View):

    def get(self, request):
        return render(request, "pages/billing/subscription_renew.html", {
            "plans": [
                {
                    "id": plan.id,
                    "name": f"{plan.name} - R$ {str(plan.value).replace('.', ',')} / {plan.get_cycle_display()}",
                }
                for plan in Plan.objects.filter(is_active=True).only("id", "name", "value", "cycle").order_by("cycle", "value", "id")
            ],
        })


class SubscriptionCompleted(View):

    def get(self, request):
        return render(request, "pages/billing/subscription_completed.html")
