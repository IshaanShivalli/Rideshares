from django.db import models
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import MinValueValidator, MaxValueValidator
from django.conf import settings

class Contact(models.Model):
    mobile_number = models.PositiveIntegerField(
        unique=True,
        validators=[MinValueValidator(1000000000), MaxValueValidator(9999999999)],
    )


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, name, password=None, **extra_fields):
        if not name:
            raise ValueError("The Name field must be set")
        user = self.model(name=name, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, name, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self.create_user(name, password, **extra_fields)


class User(AbstractUser):
    username = None
    name = models.CharField(max_length=255, unique=True)
    contact = models.OneToOneField(Contact, on_delete=models.CASCADE, null=True, blank=True)
    is_driver = models.BooleanField(default=False)
    objects = UserManager()
    city = models.CharField(max_length=100, null=True, blank=True) 
    USERNAME_FIELD = 'name'
    REQUIRED_FIELDS = ['email']


class Driver(models.Model):
    driver_user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    license_number = models.CharField(max_length=20, unique=True)
    age = models.PositiveIntegerField(null=False)
    contact = models.OneToOneField(Contact, on_delete=models.CASCADE)
    city = models.CharField(max_length=100, null=True, blank=True)
    current_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    current_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    vehicle_type = models.CharField(max_length=50, null=True, blank=True)
    upi_id = models.CharField(max_length=100, null=True, blank=True)


class Ride(models.Model):
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    driver = models.ForeignKey("Driver", on_delete=models.SET_NULL, null=True, blank=True)
    pickup = models.CharField(max_length=255)
    pickup_latitude = models.FloatField(null=True, blank=True)
    pickup_longitude = models.FloatField(null=True, blank=True)
    destination = models.CharField(max_length=255)
    destination_latitude = models.FloatField(null=True, blank=True)
    destination_longitude = models.FloatField(null=True, blank=True)
    distance = models.FloatField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    vehicle_type = models.CharField(max_length=50, default="car")
    otp = models.CharField(max_length=7, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(
        max_length=20,
        choices=[("pending", "Pending"), ("accepted", "Accepted"), ("completed", "Completed"), ("cancelled", "Cancelled")],
        default="pending"
    )
    def __str__(self):
        return f"{self.customer} - {self.pickup} to {self.destination}"




class Payment(models.Model):
    ride = models.OneToOneField(Ride, on_delete=models.CASCADE)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_method = models.CharField(max_length=50)
    payment_status = models.CharField(max_length=20)
    payment_date = models.DateTimeField(auto_now_add=True)
    
    