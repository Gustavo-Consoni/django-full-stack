from unfold.admin import ModelAdmin
from unfold.forms import UserChangeForm, UserCreationForm, AdminPasswordChangeForm
from django.contrib import admin
from django.contrib.auth.models import Group
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin
from apps.account.models import User


@admin.register(User)
class UsersAdmin(BaseUserAdmin, ModelAdmin):
    list_per_page = 20
    list_display = ["email", "username", "first_name", "last_name", "is_active", "is_staff", "is_superuser"]
    list_display_links = ["email", "username"]
    list_filter = ["is_active", "is_staff", "is_superuser", "groups"]
    search_fields = ["email", "username", "first_name", "last_name"]
    form = UserChangeForm
    add_form = UserCreationForm
    change_password_form = AdminPasswordChangeForm
    fieldsets = (
        ("Conta", {"fields": ("email", "password")}),
        ("Dados Pessoais", {"fields": ("first_name", "last_name", "cpf", "phone_number", "birth_date")}),
        ("Endereço", {"fields": ("postal_code", "state", "city", "neighborhood", "street", "address_number")}),
        ("Permissões", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Datas Importantes", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide"), "fields": ("email", "usable_password", "password1", "password2")}),
    )


admin.site.unregister(Group)
@admin.register(Group)
class GroupAdmin(BaseGroupAdmin, ModelAdmin):
    list_per_page = 20
