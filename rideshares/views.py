import json
import math
import random
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode
from urllib.request import Request, urlopen, URLError
from django.http import JsonResponse
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render, HttpResponse
from django.urls import reverse
from .models import Contact, Driver, Ride, User, Payment
from django.conf import settings

MAX_RIDE_DISTANCE_KM = Decimal("100.00")
PICKUP_ARRIVAL_RADIUS_KM = Decimal("0.50")


def render_register_with_data(request, message):
    return render(
        request,
        "rideshares/register.html",
        {
            "message": message,
            "form_data": {
                "name": request.POST.get("name", "").strip(),
                "contact": request.POST.get("contact", "").strip(),
                "city": request.POST.get("city", "").strip(),
                "is_driver": request.POST.get("is_driver") == "on",
                "license_number": request.POST.get("license_number", "").strip(),
                "age": request.POST.get("age", "").strip(),
            },
        },
    )


def to_decimal(value):
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None


def generate_otp():
    return f"{random.randint(1000000, 9999999)}"


def distance_km(lat1, lon1, lat2, lon2):
    lat1 = math.radians(float(lat1))
    lon1 = math.radians(float(lon1))
    lat2 = math.radians(float(lat2))
    lon2 = math.radians(float(lon2))

    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return Decimal(str(6371 * c)).quantize(Decimal("0.01"))


def geocode_city(city_name):
    city_name = (city_name or "").strip()
    if not city_name:
        return (None, None)

    queries = [
        f"{city_name}, India",
        city_name,
    ]

    for q in queries:
        params = urlencode({"format": "json", "limit": 1, "q": q})
        req = Request(
            f"https://nominatim.openstreetmap.org/search?{params}",
            headers={"User-Agent": "RideshareAppCS50W/1.0 (contact: ishaan@example.com)"},
        )
        try:
            with urlopen(req, timeout=8) as response:
                results = json.loads(response.read().decode("utf-8"))
            if results:
                latitude = to_decimal(results[0].get("lat"))
                longitude = to_decimal(results[0].get("lon"))
                if latitude is not None and longitude is not None:
                    return (latitude, longitude)
        except (URLError, json.JSONDecodeError, UnicodeDecodeError):
            continue

    return (None, None)


def get_verified_ride_ids(request):
    return {int(ride_id) for ride_id in request.session.get("verified_ride_ids", [])}


def store_verified_ride_id(request, ride_id):
    verified_ids = set(request.session.get("verified_ride_ids", []))
    verified_ids.add(str(ride_id))
    request.session["verified_ride_ids"] = sorted(verified_ids)


def pending_rides_near_driver(driver):
    rides = Ride.objects.filter(status="pending").order_by("-id")
    if driver.current_latitude is None or driver.current_longitude is None:
        return []

    nearby = []
    for ride in rides:
        if ride.pickup_latitude is None or ride.pickup_longitude is None:
            continue
        proximity_km = distance_km(
            driver.current_latitude,
            driver.current_longitude,
            ride.pickup_latitude,
            ride.pickup_longitude,
        )
        if proximity_km <= MAX_RIDE_DISTANCE_KM:
            ride.driver_proximity_km = proximity_km
            nearby.append(ride)
    return nearby


def index(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return HttpResponseRedirect(reverse("login"))


def login_view(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        password = request.POST.get("password", "")
        try:
            user_obj = User.objects.get(name=name)
        except User.DoesNotExist:
            user_obj = None

        if user_obj is not None and user_obj.check_password(password) and user_obj.is_active:
            auth_login(request, user_obj)
            return redirect("dashboard")
        return render(request, "rideshares/login.html", {"message": "Invalid username or password"})
    return render(request, "rideshares/login.html")


def logout_view(request):
    auth_logout(request)
    return redirect("login")


def register(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        password = request.POST.get("password")
        confirm_password = request.POST.get("confirm_password")
        contact_number = request.POST.get("contact", "").strip()
        city = request.POST.get("city", "").strip()
        is_driver = request.POST.get("is_driver") == "on"
        license_number = request.POST.get("license_number", "").strip().upper()
        vehicle_type = request.POST.get("vehicle_type", "car")
        age = request.POST.get("age", "").strip()

        if password != confirm_password:
            return render_register_with_data(request, "Passwords do not match")

        if not contact_number.isdigit() or len(contact_number) != 10:
            return render_register_with_data(request, "Enter a valid 10-digit mobile number")

        if is_driver:
            if not license_number:
                return render_register_with_data(request, "Driver license number is required")
            if not age.isdigit() or int(age) < 18:
                return render_register_with_data(request, "Driver age must be 18 or above")

        try:
            contact = Contact.objects.create(mobile_number=contact_number)
            user = User.objects.create_user(
                name=name,
                password=password,
                contact=contact,
                city=city,
                is_driver=is_driver,
            )
            if is_driver:
                Driver.objects.create(
                    driver_user=user,
                    license_number=license_number,
                    age=int(age),
                    contact=contact,
                    vehicle_type=vehicle_type,
                )
        except IntegrityError:
            return render_register_with_data(
                request,
                "This name, mobile number, or driver license is already registered",
            )

        auth_login(request, user)
        return redirect("dashboard")

    return render(request, "rideshares/register.html")


@login_required
def accept_ride(request, ride_id):
    if request.method != "POST":
        return redirect("driver_dashboard")

    if not request.user.is_driver:
        return redirect("dashboard")

    driver = Driver.objects.filter(driver_user=request.user).first()
    if not driver:
        return redirect("register")

    ride = get_object_or_404(Ride, id=ride_id, status="pending")
    if driver.current_latitude is None or driver.current_longitude is None:
        return redirect(f"{reverse('driver_dashboard')}")

    if ride.pickup_latitude is None or ride.pickup_longitude is None:
        return redirect(f"{reverse('driver_dashboard')}")

    proximity_km = distance_km(
        driver.current_latitude,
        driver.current_longitude,
        ride.pickup_latitude,
        ride.pickup_longitude,
    )
    if proximity_km > MAX_RIDE_DISTANCE_KM:
        return redirect(f"{reverse('driver_dashboard')}")

    ride.driver = driver
    ride.status = "accepted"
    ride.save()
    return redirect("driver_dashboard")

@login_required
def booking_history(request):
    rides = Ride.objects.filter(customer=request.user).order_by('-created_at')
    return render(request, 'rideshares/booking_history.html', {'rides': rides})


@login_required
def cancel_ride(request, ride_id):
    ride = get_object_or_404(Ride, id = ride_id)
    if ride.status in ["pending", "accepted"] :
        if ride.customer == request.user:
            ride.status = "cancelled"
            ride.save(update_fields=["status"])
        elif ride.driver and ride.driver.driver_user == request.user:
            ride.status = "cancelled"
            ride.save(update_fields=["status"])
    
    if request.user.is_driver:
        return redirect("driver_dashboard")
    return redirect("dashboard")

@login_required
def verify_ride_otp(request, ride_id):
    if request.method != "POST" or not request.user.is_driver:
        return redirect("dashboard")

    driver = get_object_or_404(Driver, driver_user=request.user)
    ride = get_object_or_404(Ride, id=ride_id, driver=driver, status="accepted")

    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"

    if driver.current_latitude is None or driver.current_longitude is None:
        if is_ajax:
            return JsonResponse({"success": False, "error": "Driver location not available."})
        return redirect(reverse('driver_dashboard'))

    proximity_to_pickup = distance_km(driver.current_latitude, driver.current_longitude, ride.pickup_latitude, ride.pickup_longitude)
    if proximity_to_pickup > PICKUP_ARRIVAL_RADIUS_KM:
        if is_ajax:
            return JsonResponse({"success": False, "error": "You are not close enough to the pickup location to verify OTP."})
        return redirect(reverse('driver_dashboard'))

    otp = request.POST.get("otp", "").strip()
    if otp == ride.otp:
        ride.status = "completed"
        ride.save(update_fields=["status"])
        store_verified_ride_id(request, ride.id)
        
        payment_redirect_url = reverse("payment", args=[ride.id])
        if is_ajax:
            return JsonResponse({"success": True, "redirect_url": payment_redirect_url})
        return redirect(payment_redirect_url)

    if is_ajax:
        return JsonResponse({"success": False, "error": "Incorrect OTP"})
    return redirect(reverse('driver_dashboard'))

@login_required
def driver_dashboard(request):
    if not request.user.is_driver:
        return redirect("dashboard")

    driver = get_object_or_404(Driver, driver_user=request.user)
    message = request.GET.get("message")

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "update_location":
            lat = to_decimal(request.POST.get("latitude"))
            lng = to_decimal(request.POST.get("longitude"))
            if lat is not None and lng is not None:
                driver.current_latitude = lat
                driver.current_longitude = lng
                driver.save(update_fields=["current_latitude", "current_longitude"])
            if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                return JsonResponse({"status": "ok"})
            return redirect("driver_dashboard")

        elif action == "use_registered_city":
            city = (request.user.city or "").strip()
            if not city:
                message = "No registered city on your account. Please update your profile."
            else:
                lat, lng = geocode_city(city)
                if lat is None or lng is None:
                    if driver.current_latitude is None or driver.current_longitude is None:
                        message = f"Could not resolve '{city}' to map coordinates. Try 'Share Current Location' instead."
                    else:
                        return redirect("driver_dashboard")
                else:
                    driver.current_latitude = lat
                    driver.current_longitude = lng
                    driver.save(update_fields=["current_latitude", "current_longitude"])
                    return redirect("driver_dashboard")
    latitude = driver.current_latitude
    longitude = driver.current_longitude

    if latitude is None or longitude is None:
        latitude, longitude = geocode_city(request.user.city)

    if latitude is None or longitude is None:
        if not message:
            message = (
                f"No location set. Share your current location or click "
                f"'Use Registered City' to set one."
                + (f" (Registered city: '{request.user.city}')" if request.user.city else
                   " (No city registered on your account.)")
            )
        pending_rides = []
        accepted_rides = []
        pickup_route_ride = None
        selected_map_ride = None
    else:
        pending_rides = []
        for ride in Ride.objects.filter(status="pending").order_by("-id"):
            if ride.pickup_latitude and ride.pickup_longitude:
                proximity_km = distance_km(latitude, longitude, ride.pickup_latitude, ride.pickup_longitude)
                if proximity_km <= MAX_RIDE_DISTANCE_KM:
                    ride.driver_proximity_km = proximity_km
                    pending_rides.append(ride)

        accepted_rides = list(Ride.objects.filter(driver=driver, status="accepted").order_by("-id"))
        verified_ids = get_verified_ride_ids(request)
        selected_map_ride = None
        pickup_route_ride = None
        verified_param = request.GET.get("verified")

        for ride in accepted_rides:
            ride.destination_verified = ride.id in verified_ids
            if ride.pickup_latitude and ride.pickup_longitude:
                ride.pickup_proximity_km = distance_km(latitude, longitude, ride.pickup_latitude, ride.pickup_longitude)
            else:
                ride.pickup_proximity_km = None

            ride.can_verify_otp = True 

            if not ride.destination_verified and pickup_route_ride is None:
                pickup_route_ride = ride
            if ride.destination_verified and (selected_map_ride is None or str(ride.id) == verified_param):
                selected_map_ride = ride

    return render(
        request,
        "rideshares/driver_dashboard.html",
        {
            "rides": pending_rides,
            "accepted_rides": accepted_rides,
            "driver": driver,
            "driver_latitude": str(latitude) if latitude is not None else "",
            "driver_longitude": str(longitude) if longitude is not None else "",
            "message": message,
            "pickup_arrival_radius_km": str(PICKUP_ARRIVAL_RADIUS_KM.quantize(Decimal("0.00"))),
            "pickup_route_ride": pickup_route_ride,
            "selected_map_ride": selected_map_ride,
            "google_maps_api_key": settings.GOOGLE_MAPS_API_KEY,
        },
    )

@login_required
def customer_dashboard(request):
    rides = Ride.objects.filter(customer=request.user).order_by("-id")
    return render(request, "rideshares/customer_dashboard.html", {"rides": rides})

@login_required
def ride_status(request, ride_id):
    ride = get_object_or_404(Ride, id=ride_id)
    
    is_customer = (ride.customer == request.user)
    is_driver = (ride.driver and ride.driver.driver_user == request.user)
    if not is_customer and not is_driver:
        return JsonResponse({"error": "Unauthorized"}, status=403)

    data = {
        "status": ride.status,
        "pickup_lat": ride.pickup_latitude,
        "pickup_lng": ride.pickup_longitude,
        "dest_lat": ride.destination_latitude,
        "dest_lng": ride.destination_longitude,
        "vehicle_type": ride.vehicle_type,
    }
    if ride.status == "completed":
        data["payment_url"] = reverse("payment", args=[ride.id])
    return JsonResponse(data)

@login_required
def driver_location(request, ride_id):
    ride = get_object_or_404(Ride, id=ride_id)
    if not ride.driver:
        return JsonResponse({"lat": None, "lng": None})
    driver = ride.driver
    return JsonResponse({
        "lat": float(driver.current_latitude) if driver.current_latitude else None,
        "lng": float(driver.current_longitude) if driver.current_longitude else None,
    })


@login_required
def complete_ride(request, ride_id):
    ride = get_object_or_404(Ride, id=ride_id, driver__driver_user=request.user)
    ride.status = "completed"
    ride.save(update_fields=["status"])
    return redirect("driver_dashboard")


@login_required
def settings_view(request):
    user = request.user
    message = None
    error = None

    if request.method == "POST":
        new_user_city = request.POST.get("user_city", "").strip() 

        user_city_changed = False
        if new_user_city != (user.city or ""): 
            if new_user_city:
                lat, lng = geocode_city(new_user_city)
                if lat is not None and lng is not None:
                    user.city = new_user_city
                    user_city_changed = True
                else:
                    error = f"Could not resolve '{new_user_city}' to map coordinates. Please enter a valid city."
            else:
                user.city = None 
                user_city_changed = True
        
        if user_city_changed and not error:
            user.save(update_fields=["city"])
            message = "Your city updated successfully."

        if user.is_driver and not error:
            driver = get_object_or_404(Driver, driver_user=user)
            
            new_license_number = request.POST.get("license_number", "").strip().upper()
            new_age_str = request.POST.get("age", "").strip()
            new_vehicle_type = request.POST.get("vehicle_type", "").strip()
            new_upi_id = request.POST.get("upi_id", "").strip()

            driver_updated = False
            
            if new_license_number != driver.license_number:
                if not new_license_number:
                    error = "Driver license number cannot be empty."
                elif Driver.objects.filter(license_number=new_license_number).exclude(pk=driver.pk).exists():
                    error = "This license number is already registered to another driver."
                else:
                    driver.license_number = new_license_number
                    driver_updated = True
            
            if not error:
                if new_age_str != str(driver.age): 
                    if new_age_str:
                        try:
                            new_age = int(new_age_str)
                            if new_age < 18:
                                error = "Driver age must be 18 or above."
                            else:
                                driver.age = new_age
                                driver_updated = True
                        except ValueError:
                            error = "Invalid age format."
                    else:
                        error = "Driver age cannot be empty."

            if not error:
                if new_vehicle_type != driver.vehicle_type:
                    driver.vehicle_type = new_vehicle_type
                    driver_updated = True
                
            if not error and new_upi_id != driver.upi_id:
                driver.upi_id = new_upi_id
                driver_updated = True

            if driver_updated and not error:
                try:
                    driver.save()
                    if message: 
                        message += " Driver profile updated successfully."
                    else:
                        message = "Driver profile updated successfully."
                except IntegrityError:
                    error = "An error occurred while saving driver details. Please check for duplicate license numbers."
            elif not driver_updated and not error and request.POST: 
                if not message:
                    message = "No changes detected for driver profile."
                else:
                    message += " No changes detected for driver profile."

    context = {
        "message": message,
        "error": error,
        "user_city": user.city if user.city else "",
        "is_driver": user.is_driver,
    }

    if user.is_driver:
        driver = get_object_or_404(Driver, driver_user=user)
        context.update({
            "driver_license_number": driver.license_number,
            "driver_age": driver.age,
            "driver_vehicle_type": driver.vehicle_type,
            "driver_upi_id": driver.upi_id,
        })
    
    return render(request, "rideshares/settings.html", context)


@login_required
def dashboard(request):
    if request.user.is_driver:
        return redirect("driver_dashboard")

    message = None
    user_city = (request.user.city or "").strip()
    city_lat, city_lng = geocode_city(user_city) if user_city else (None, None)

    city_latitude = to_decimal(request.POST.get("city_latitude")) if request.method == "POST" else city_lat
    city_longitude = to_decimal(request.POST.get("city_longitude")) if request.method == "POST" else city_lng

    if request.method == "POST":
        pickup = request.POST.get("pickup", "").strip()
        destination = request.POST.get("destination", "").strip()
        pickup_latitude = to_decimal(request.POST.get("pickup_latitude"))
        pickup_longitude = to_decimal(request.POST.get("pickup_longitude"))
        destination_latitude = to_decimal(request.POST.get("destination_latitude"))
        destination_longitude = to_decimal(request.POST.get("destination_longitude"))
        distance = to_decimal(request.POST.get("distance"))
        vehicle_type = request.POST.get("vehicle_type", "").strip()
        price = to_decimal(request.POST.get("price"))

        if not user_city:
            message = "Please update your account with a registered city first."
        elif city_latitude is None or city_longitude is None:
            message = f"Could not resolve your registered city '{user_city}' to coordinates. Check the city name."
        elif not pickup or pickup_latitude is None or pickup_longitude is None:
            message = "Please choose a pickup location from the suggestions."
        elif not destination or destination_latitude is None or destination_longitude is None:
            message = "Please choose a destination from the suggestions."
        else:
            pickup_city_distance = distance_km(city_latitude, city_longitude, pickup_latitude, pickup_longitude)
            destination_city_distance = distance_km(city_latitude, city_longitude, destination_latitude, destination_longitude)
            actual_distance = distance_km(pickup_latitude, pickup_longitude, destination_latitude, destination_longitude)
            if pickup_city_distance > MAX_RIDE_DISTANCE_KM or destination_city_distance > MAX_RIDE_DISTANCE_KM:
                message = f"Pickup and destination must stay within {MAX_RIDE_DISTANCE_KM} km of {user_city}."
            elif actual_distance > MAX_RIDE_DISTANCE_KM:
                message = "Destination must be within 100 km of your pickup location."
            else:
                base_fare = Decimal("30.00")
                rate_per_km = Decimal("20.00") if vehicle_type == "car" else Decimal("10.00")
                
                traffic_multiplier = Decimal(str(random.uniform(1.0, 1.4)))
                
                calculated_price = (base_fare + (actual_distance * rate_per_km)) * traffic_multiplier
                
                ride_distance = distance if distance is not None else actual_distance
                ride_price = price if price is not None else calculated_price

                Ride.objects.create(
                    customer=request.user, pickup=pickup, destination=destination,
                    pickup_latitude=pickup_latitude, pickup_longitude=pickup_longitude,
                    destination_latitude=destination_latitude, destination_longitude=destination_longitude,
                    distance=ride_distance.quantize(Decimal("0.01")), price=ride_price.quantize(Decimal("0.01")),
                    vehicle_type=vehicle_type, otp=generate_otp(), status="pending",
                )
                return redirect("customer_dashboard")

    active_ride = Ride.objects.filter(
        customer=request.user, status__in=["pending", "accepted"]
    ).order_by("-id").first()

    return render(request, "rideshares/dashboard.html", {
        "max_distance_km": str(MAX_RIDE_DISTANCE_KM.quantize(Decimal("0.00"))),
        "message": message,
        "active_ride": active_ride,
        "city_lat": str(city_lat) if city_lat is not None else "",
        "city_lng": str(city_lng) if city_lng is not None else "",
    })


@login_required
def payment(request, ride_id):
    ride = get_object_or_404(Ride, id=ride_id, status="completed")

    is_customer = (ride.customer == request.user)
    is_driver = (ride.driver and ride.driver.driver_user == request.user)

    if not is_customer and not is_driver:
        return redirect("dashboard")

    driver_upi = ride.driver.upi_id if ride.driver else None
    upi_url = ""
    if driver_upi and ride.driver:
        upi_params = {
            'pa': driver_upi,
            'pn': ride.driver.driver_user.name,
            'am': str(ride.price),
            'cu': 'INR',
            'tn': f"Ride-{ride.id}"
        }
        upi_url = f"upi://pay?{urlencode(upi_params)}"

    context = {
        "ride": ride,
        "is_customer": is_customer,
        "is_driver": is_driver,
        "already_paid": hasattr(ride, 'payment'),
        "payment": getattr(ride, 'payment', None),
        "driver_upi": driver_upi,
        "upi_url": upi_url,
    }

    if is_customer and request.method == "POST":
        if not hasattr(ride, 'payment'): 
            payment_method = request.POST.get("payment_method", "card")
            Payment.objects.create(
                ride=ride,
                amount=ride.price,
                payment_method=payment_method,
                payment_status="paid"
            )
            return redirect("dashboard")

    return render(request, "rideshares/payment.html", context)