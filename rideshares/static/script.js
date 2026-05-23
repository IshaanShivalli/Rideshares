const DEFAULT_CENTER = [20.5937, 78.9629];
const DEFAULT_ZOOM = 13;

const RATES = {
  car: 20,
  bike: 10
};

let map;
let cityCenter = null;
let cityCircle = null;
let cityMarker = null;
let pickupMarker = null;
let destinationMarker = null;
let routeControl = null;
let pickupPoint = null;
let destinationPoint = null;
let mainMapDriverMarker = null;
let activeRideRoutePlotted = false;

function setStatus(message, tone) {
  tone = tone || "muted";
  var el = document.getElementById("location_status");
  if (!el) return;
  el.className = "small mb-3 text-" + tone;
  el.textContent = message;
}

function haversineKm(a, b) {
  var R = 6371;
  var dLat = (b.lat - a.lat) * Math.PI / 180;
  var dLng = (b.lng - a.lng) * Math.PI / 180;
  var x = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
    Math.cos(a.lat * Math.PI / 180) * Math.cos(b.lat * Math.PI / 180) *
    Math.sin(dLng / 2) * Math.sin(dLng / 2);
  return R * 2 * Math.atan2(Math.sqrt(x), Math.sqrt(1 - x));
}

function isWithinAllowedRange(point) {
  return cityCenter && haversineKm(cityCenter, point) <= MAX_DISTANCE_KM;
}

function setCityCoordinates(point) {
  var latEl = document.getElementById("city_latitude");
  var lngEl = document.getElementById("city_longitude");
  if (latEl) latEl.value = point.lat;
  if (lngEl) lngEl.value = point.lng;
}

function clearRouteOutputs() {
  document.getElementById("dist_text").innerText = "-";
  document.getElementById("price_text").innerText = "-";
  document.getElementById("distance").value = "";
  document.getElementById("price").value = "";
}

function clearRoute() {
  if (routeControl) {
    map.removeControl(routeControl);
    routeControl = null;
  }
  clearRouteOutputs();
}

var _searchController = null;

function searchPlaces(query, callback) {
  if (!query || !cityCenter) return callback([]);

  if (_searchController) _searchController.abort();
  _searchController = new AbortController();

  var url = "https://nominatim.openstreetmap.org/search"
    + "?format=json&limit=7&addressdetails=1"
    + "&q=" + encodeURIComponent(query + " " + USER_CITY)
    + "&viewbox=" + buildViewbox()
    + "&bounded=0"
    + "&countrycodes=in";

  fetch(url, { signal: _searchController.signal })
    .then(function(r) { return r.json(); })
    .then(function(results) {
      var filtered = (results || []).filter(function(place) {
        var point = { lat: parseFloat(place.lat), lng: parseFloat(place.lon) };
        return isWithinAllowedRange(point);
      });
      callback(filtered);
    })
    .catch(function(err) {
      if (err.name !== "AbortError") console.error("Place search:", err);
    });
}

function buildViewbox() {
  if (!cityCenter) return "";
  var deg = (MAX_DISTANCE_KM / 111);
  return [
    (cityCenter.lng - deg).toFixed(4), (cityCenter.lat + deg).toFixed(4),
    (cityCenter.lng + deg).toFixed(4), (cityCenter.lat - deg).toFixed(4)
  ].join(",");
}

function fillLocation(prefix, place) {
  var point = { lat: parseFloat(place.lat), lng: parseFloat(place.lon) };
  var displayName = place.display_name;

  var displayInputId = (prefix === "pickup") ? "pickup_display" : "destination_input";
  document.getElementById(displayInputId).value = displayName;
  document.getElementById(prefix).value = displayName;
  document.getElementById(prefix + "_latitude").value = point.lat;
  document.getElementById(prefix + "_longitude").value = point.lng;

  if (prefix === "pickup") {
    pickupPoint = point;
    if (pickupMarker) map.removeLayer(pickupMarker);
    pickupMarker = L.marker([point.lat, point.lng]).addTo(map);
  } else {
    destinationPoint = point;
    if (destinationMarker) map.removeLayer(destinationMarker);
    destinationMarker = L.marker([point.lat, point.lng]).addTo(map);
  }
  map.setView([point.lat, point.lng], 17);
  updateRoute();
}

function renderSuggestions(listEl, prefix, places) {
  listEl.innerHTML = "";
  if (!places.length) { listEl.style.display = "none"; return; }

  places.forEach(place => {
    const li = document.createElement("li");
    li.textContent = place.display_name;
    li.addEventListener("mousedown", (e) => {
      e.preventDefault();
      listEl.style.display = "none";
      fillLocation(prefix, place);
    });
    listEl.appendChild(li);
  });
  listEl.style.display = "block";
}

function bindSearch(inputId, listId, prefix) {
  const input = document.getElementById(inputId);
  const list = document.getElementById(listId);
  if (!input || !list) return;

  let debounceTimer;
  input.addEventListener("input", () => {
    const query = input.value.trim();
    clearTimeout(debounceTimer);
    if (query.length < 2) { list.style.display = "none"; return; }
    debounceTimer = setTimeout(() => {
      searchPlaces(query, (places) => {
        renderSuggestions(list, prefix, places);
      });
    }, 150);
  });

  input.addEventListener("blur", () => {
    setTimeout(() => { list.style.display = "none"; }, 200);
  });
}

function selectVehicle(value, imgSrc, labelText) {
  const hiddenInput = document.getElementById("vehicle_type");
  const labelContainer = document.getElementById("vehicle_label_container");
  const previewImg = document.getElementById("vehicle_preview_img");

  if (hiddenInput) hiddenInput.value = value;
  if (labelContainer) {
    labelContainer.innerHTML = `<img src="${imgSrc}" style="width: 30px; height: 20px; object-fit: contain; margin-right: 10px;"> ${labelText}`;
  }
  if (previewImg) previewImg.src = imgSrc;

  updateRoute();
}
window.selectVehicle = selectVehicle;

function updateRoute() {
  if (!pickupPoint || !destinationPoint) { clearRoute(); return; }
  if (routeControl) map.removeControl(routeControl);

  const vehicleType = document.getElementById("vehicle_type")?.value || "car";
  const rate = RATES[vehicleType];
  const baseFare = 30;
  const trafficMultiplier = 1.2; 

  routeControl = L.Routing.control({
    waypoints: [
      L.latLng(pickupPoint.lat, pickupPoint.lng),
      L.latLng(destinationPoint.lat, destinationPoint.lng)
    ],
    addWaypoints: false,
    draggableWaypoints: false,
    show: false
  }).on('routesfound', function(e) {
    var route = e.routes[0];
    var distanceKm = (route.summary.totalDistance / 1000).toFixed(2);
    var price = Math.round((baseFare + (Number(distanceKm) * rate)) * trafficMultiplier);
    document.getElementById("dist_text").innerText = distanceKm;
    document.getElementById("price_text").innerText = price;
    document.getElementById("distance").value = distanceKm;
    document.getElementById("price").value = price;
  }).addTo(map);
}

function initMap() {
  var centerCoords = CITY_LAT && CITY_LNG ? [CITY_LAT, CITY_LNG] : DEFAULT_CENTER;
  map = L.map('map').setView(centerCoords, DEFAULT_ZOOM);

  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '&copy; OpenStreetMap'
  }).addTo(map);

  if (!CITY_LAT || !CITY_LNG) {
    setStatus("City coordinates unavailable. Check your registered city name.", "danger");
  } else {
    cityCenter = { lat: CITY_LAT, lng: CITY_LNG };
    setCityCoordinates(cityCenter);
    
    cityCircle = L.circle([CITY_LAT, CITY_LNG], {
      radius: MAX_DISTANCE_KM * 1000,
      color: '#0d6efd',
      fillOpacity: 0.1
    }).addTo(map);

    L.marker([CITY_LAT, CITY_LNG]).addTo(map).bindPopup(USER_CITY).openPopup();
    map.fitBounds(cityCircle.getBounds());
    setStatus("Map locked to " + USER_CITY + " and nearby areas within " + MAX_DISTANCE_KM + " km.", "muted");
  }

  bindSearch("pickup_display", "pickup_suggestions", "pickup");
  bindSearch("destination_input", "destination_suggestions", "destination");
  
  const initialType = document.getElementById("vehicle_type")?.value || 'car';
  const initialImg = initialType === 'car' ? "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcRdhkPhXPe44xduyT9Ng-Vng3w76xewZW-7ng&s" : "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcQInNfBFEhH5ZCt_-YvdIVC49UB5rWdgVkEtg&s";
  const initialLabel = initialType === 'car' ? "Car ($20/km)" : "Bike ($10/km)";
  selectVehicle(initialType, initialImg, initialLabel);

  const useLocBtn = document.getElementById("use_location_btn");
  if (useLocBtn) {
    useLocBtn.addEventListener("click", () => {
      if (!navigator.geolocation) {
        setStatus("Geolocation is not supported by your browser.", "danger");
        return;
      }
      setStatus("Detecting location...", "muted");
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          const point = { lat: pos.coords.latitude, lng: pos.coords.longitude };
          if (!isWithinAllowedRange(point)) {
            setStatus(`Your location is outside the allowed ${MAX_DISTANCE_KM} km range of ${USER_CITY}.`, "danger");
            return;
          }
          fetch(`https://nominatim.openstreetmap.org/reverse?format=json&lat=${point.lat}&lon=${point.lng}`)
            .then(r => r.json())
            .then(data => {
              fillLocation("pickup", { lat: point.lat, lon: point.lng, display_name: data.display_name || "Current Location" });
              setStatus("Location set to current position.", "success");
            })
            .catch(() => setStatus("Location detected, but address could not be resolved.", "warning"));
        },
        () => setStatus("Location access denied.", "danger"),
        { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }
      );
    });
  }

  if (typeof ACTIVE_RIDE_ID !== 'undefined' && ACTIVE_RIDE_ID) {
    monitorRideStatus(ACTIVE_RIDE_ID);
  }
}

function monitorRideStatus(rideId) {
  const interval = setInterval(async () => {
    try {
      const response = await fetch(`/ride-status/${rideId}/`);
      const data = await response.json();
      
      if (data.status === 'completed' && data.payment_url) {
        clearInterval(interval);
        window.location.href = data.payment_url;
      } else if (data.status === 'accepted' || data.status === 'pending') {
        if (!activeRideRoutePlotted && data.pickup_lat && data.dest_lat) {
          pickupPoint = { lat: data.pickup_lat, lng: data.pickup_lng };
          destinationPoint = { lat: data.dest_lat, lng: data.dest_lng };
          if (pickupMarker) map.removeLayer(pickupMarker);
          pickupMarker = L.marker([pickupPoint.lat, pickupPoint.lng]).addTo(map).bindPopup("Pickup");
          
          if (destinationMarker) map.removeLayer(destinationMarker);
          destinationMarker = L.marker([destinationPoint.lat, destinationPoint.lng]).addTo(map).bindPopup("Destination");

          const vehicleInput = document.getElementById("vehicle_type");
          if (vehicleInput && data.vehicle_type) {
            vehicleInput.value = data.vehicle_type;
          }
          
          updateRoute();
          
          const group = new L.featureGroup([pickupMarker, destinationMarker]);
          map.fitBounds(group.getBounds().pad(0.1));
          activeRideRoutePlotted = true;
        }
        
        updateDriverLocationOnMap(rideId);
        }
      } else if (data.status === 'cancelled') {
        clearInterval(interval);
        window.location.reload();
      }
    } catch (err) {
      console.error("Status check failed:", err);
    }
  }, 3000);
}

async function updateDriverLocationOnMap(rideId) {
  try {
    const response = await fetch(`/driver-location/${rideId}/`);
    const data = await response.json();
    if (data.lat && data.lng) {
      const latLng = [data.lat, data.lng];
      if (!mainMapDriverMarker) {
        const driverIcon = L.icon({
          iconUrl: 'https://cdn-icons-png.flaticon.com/512/3202/3202926.png',
          iconSize: [32, 32],
          iconAnchor: [16, 16]
        });
        mainMapDriverMarker = L.marker(latLng, { icon: driverIcon }).addTo(map).bindPopup("Your Driver");
      } else {
        mainMapDriverMarker.setLatLng(latLng);
      }
    }
  } catch (err) {
    console.error("Driver location fetch failed:", err);
  }
}

window.initMap = initMap;