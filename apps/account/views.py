from django.views import View
from django.contrib import messages
from django.urls import reverse_lazy
from django.shortcuts import render, redirect
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth import authenticate, login, logout, views
from apps.account.forms import LoginForm
from apps.notification.models import WebpushSubscription


class Login(View):

    def get(self, request):
        if request.user.is_authenticated:
            return redirect("home")

        return render(request, "pages/account/login.html")

    def post(self, request):
        form = LoginForm(request.POST)
        if form.is_valid():
            data = form.cleaned_data
        else:
            return render(request, "pages/account/login.html", {"form": form})

        user = authenticate(request, username=data["email"], password=data["password"])
        if not user:
            messages.error(request, "Email ou senha incorretos")
            return render(request, "pages/account/login.html")

        if user.is_active:
            login(request, user)
            next_url = request.GET.get("next")
            return redirect(next_url if next_url else "home")
        else:
            messages.error(request, "Realize uma assinatura para ativar sua conta")
            return redirect("login")


class Logout(View):

    def get(self, request):
        if request.user.is_authenticated and (endpoint := request.session.get("webpush_endpoint")):
            WebpushSubscription.objects.filter(
                user=request.user,
                endpoint=endpoint,
            ).delete()

        logout(request)
        return redirect("login")


class PasswordReset(views.PasswordResetView):
    template_name = "pages/account/password_reset_form.html"
    email_template_name = "pages/account/password_reset_email.html"
    success_url = reverse_lazy("password_reset_done")


class PasswordResetDone(views.PasswordResetDoneView):
    template_name = "pages/account/password_reset_done.html"


class PasswordResetConfirm(views.PasswordResetConfirmView):
    template_name = "pages/account/password_reset_confirm.html"
    success_url = reverse_lazy("login")

    def form_valid(self, form):
        messages.success(self.request, "Senha redefinida")
        return super().form_valid(form)


class DeleteAccount(View):

    def get(self, request):
        return render(request, "pages/account/delete_account.html")

    def post(self, request):
        logout(request)
        messages.success(request, "Sua conta foi excluída")
        return redirect("login")


class Profile(LoginRequiredMixin, View):

    def get(self, request):
        return render(request, "pages/account/profile.html")
