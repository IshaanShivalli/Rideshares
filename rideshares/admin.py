from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django import forms
from django.contrib.auth.forms import ReadOnlyPasswordHashField
from .models import User, Contact, Driver, Ride

class UserCreationForm(forms.ModelForm):
    password1 = forms.CharField(label="Password", widget=forms.PasswordInput)
    password2 = forms.CharField(label="Password confirmation", widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ("name", "email", "city", "is_driver")

    def clean_password2(self):
        pw1 = self.cleaned_data.get("password1")
        pw2 = self.cleaned_data.get("password2")
        if pw1 and pw2 and pw1 != pw2:
            raise forms.ValidationError("Passwords don't match")
        return pw2

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user

class UserChangeForm(forms.ModelForm):
    password = ReadOnlyPasswordHashField()

    class Meta:
        model = User
        fields = ("name", "email", "password", "city", "is_driver")

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    form = UserChangeForm
    add_form = UserCreationForm

    list_display = ("id", "name", "city", "is_driver")
    search_fields = ("name", "email")
    ordering = ("name",)

    fieldsets = (
        (None, {"fields": ("name", "password")}),
        ("Personal info", {"fields": ("city", "contact")}),
    )
    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("name", "email", "city", "is_driver", "password1", "password2"),
        }),
    )

@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ("id", "mobile_number")
    search_fields = ("mobile_number",)

@admin.register(Driver)
class DriverAdmin(admin.ModelAdmin):
    list_display = ("id", "driver_user", "license_number", "vehicle_type", "city", "upi_id")
    list_filter = ("vehicle_type", "city")
    search_fields = ("driver_user__name", "license_number")

@admin.register(Ride)
class RideAdmin(admin.ModelAdmin):
    list_display = ("id", "customer", "driver", "status", "price", "vehicle_type", "created_at")
    list_filter = ("status", "vehicle_type", "created_at")
    search_fields = ("customer__name", "driver__driver_user__name", "pickup", "destination")
