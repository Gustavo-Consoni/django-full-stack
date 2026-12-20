from django.urls import path
from apps.account import views, api


urlpatterns = [
    path("entrar", views.Login.as_view(), name="login"),
    path("sair", views.Logout.as_view(), name="logout"),

    path("redefinir-senha", views.PasswordReset.as_view(), name="password_reset"),
    path("redefinir-senha-concluir", views.PasswordResetDone.as_view(), name="password_reset_done"),
    path("redefinir-senha-confirmar/<uidb64>/<token>", views.PasswordResetConfirm.as_view(), name="password_reset_confirm"),
    path("excluir-conta", views.DeleteAccount.as_view(), name="delete_account"),

    path("perfil", views.Profile.as_view(), name="profile"),

    path("api/profile", api.ProfileData.as_view(), name="profile_data"),
    path("api/profile/update", api.ProfileUpdate.as_view(), name="profile_update"),
]
