# Rideshare Web Application

This project is a Django-based rideshare application built as a full-stack web app. It supports two types of users: customers who book rides and drivers who accept rides, navigate to pickup locations, verify OTPs, and complete the ride. The app includes basic ride tracking, geocoding of cities, driver location updates, and OTP-based ride confirmation.

## Project Summary

The app is designed to mimic a simple rideshare system with the following primary features:

- Registered users can log in as either customers or drivers.
- Customers can request rides by setting pickup and destination locations.
- Drivers can view pending nearby rides, accept a ride, and navigate toward the pickup location.
- OTP verification is used to confirm pickup and complete the ride.
- The customer dashboard can track driver location for accepted rides in real time.
- Location data is stored using latitude/longitude coordinates and displayed on maps.

The main directory contains the Django project `rideshare` and the application `rideshares`.

## Distinctiveness and Complexity

This project is distinct from a simple template app because it combines the following elements in a single working system:

- A custom user model with driver-specific fields, including a separate `Driver` model linked to the user account.
- A complete ride lifecycle: request, accept, verify, complete, and track.
- OTP generation and validation logic that is integrated with ride status updates.
- Real-time driver tracking via a dedicated JSON API endpoint and frontend map polling.
- Geocoding using OpenStreetMap Nominatim to resolve city names into coordinates for default locations.
- A transition between customer and driver roles with separate dashboard flows.
- Proximity-based driver actions that control when OTP verification is allowed.

The complexity is evident in the backend logic and user flows:

- The `Ride` model stores full ride metadata, including pickup/destination coordinates, price, OTP, status, and vehicle type.
- The `Driver` model stores driver location state and can be updated from the UI.
- The app file structure includes URL routing, custom authentication flows, AJAX submission for OTP verification, and dynamic map rendering.
- The project includes both strong server-side behavior and interactive client-side UI behavior for tracking and map-based workflows.

Together, these pieces make this project more than a basic CRUD app. It is a small but real rideshare simulation with live location, OTP-based security, and multi-role workflows.

## What’s contained in each file I created

- `README.md` — This file. It explains the project, its architecture, the distinctiveness and complexity, setup instructions, and notes for staff.
- `requirements.txt` — Declares the Python package dependency needed to run the project.

If additional files were added or modified during development in this environment, they are part of the existing Django app structure, but these two files are specifically created here to satisfy the documentation and dependency requirements.

## Core Project Files and Their Purpose

While I did not create the whole project from scratch in this environment, the following major files are central to the app:

- `manage.py` — Django command-line utility for development tasks.
- `rideshare/settings.py` — Django settings, database configuration, installed apps, middleware, and static files configuration.
- `rideshare/urls.py` — Root URL configuration that includes the `rideshares` app routes.
- `rideshares/models.py` — Defines `User`, `Contact`, `Driver`, `Ride`, and `Payment` models.
- `rideshares/views.py` — Contains the core application logic for registration, login, dashboards, ride creation, accepting rides, OTP verification, location updates, and payment logic.
- `rideshares/urls.py` — App-level route definitions for customer and driver actions.
- `rideshares/templates/rideshares/*.html` — HTML templates for login, registration, customer dashboard, driver dashboard, ride history, payment, and settings.
- `rideshares/static/script.js` — Client-side JavaScript used for map initialization, ride tracking, and form interactions.

## How to run the application

1. Create and activate a Python virtual environment in the project root:

```bash
python -m venv venv
venv\Scripts\activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Apply database migrations:

```bash
python manage.py migrate
```

4. Create a superuser if needed for admin access:

```bash
python manage.py createsuperuser
```

5. Run the development server:

```bash
python manage.py runserver
```

6. Open the application in a browser at:

```text
http://127.0.0.1:8000/
```

## Additional information staff should know

- The app uses SQLite by default (`db.sqlite3` in the main project root).
- `DEBUG` is enabled in the settings for development purposes.
- A Google Maps API key is present in `rideshare/settings.py`, but the project primarily uses Leaflet and OpenStreetMap for map rendering.
- OTP verification is implemented on the driver side and can be toggled by adjusting the proximity check logic in `rideshares/views.py`.
- Driver location is provided through the `/driver-location/<ride_id>/` endpoint, making it possible for the customer dashboard to poll and display live tracking.
- The project uses a custom `User` model with `name` as the username field and a boolean `is_driver` flag for role separation.
- Geocoding is done with standard library modules (`urllib.request`) against the OpenStreetMap Nominatim service, so no extra HTTP client package is required.

## Dependencies

This project requires:

- Django==5.2.13

The only package explicitly required here is Django. Standard library modules handle HTTP requests, JSON, math, and URL processing for geocoding.

## Notes on development

- The app includes separate dashboards for customers and drivers, with ride acceptance and route display logic.
- The driver dashboard includes an OTP entry form and a separate destination map after successful OTP verification.
- Customer-side ride tracking is supported for accepted rides using Leaflet map updates from driver location polling.
- The payment view is simplified and integrated into the ride lifecycle.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
