from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('register/', views.register, name='register'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('driver-dashboard/', views.driver_dashboard, name='driver_dashboard'),
    path('accept-ride/<int:ride_id>/', views.accept_ride, name='accept_ride'),
    path('verify-ride-otp/<int:ride_id>/', views.verify_ride_otp, name='verify_ride_otp'),
    path('customer-dashboard/', views.customer_dashboard, name='customer_dashboard'),
    path('booking-history/', views.booking_history, name='booking_history'),
    path('cancel-ride/<int:ride_id>/', views.cancel_ride, name='cancel_ride'),
    path('complete-ride/<int:ride_id>/', views.complete_ride, name='complete_ride'),
    path('driver-location/<int:ride_id>/', views.driver_location, name='driver_location'),
    path('ride-status/<int:ride_id>/', views.ride_status, name='ride_status'),
    path('settings/', views.settings_view, name='settings'),
    path('payment/<int:ride_id>/', views.payment, name='payment'),
    path('payment-success/<int:ride_id>/', views.payment, name='payment_success'),

]