// Set an apiary's latitude and longitude by putting a pin on a map
// (card 946), on the add and change apiary forms.
// Reads {{ mapStart|json_script:"map-start" }}: {lat, lng, zoom, pin}.
// Clicking the map or dragging the pin fills in the latitude and
// longitude boxes; typing in the boxes moves the pin.
(function () {
  "use strict";

  var PLACES = 7; // the model keeps 7 decimal places

  function setup() {
    var mapEl = document.getElementById("ap_map_picker");
    var startEl = document.getElementById("map-start");
    var latBox = document.getElementById("id_latitude");
    var lngBox = document.getElementById("id_longitude");
    if (!mapEl || !startEl || !latBox || !lngBox || typeof L === "undefined") {
      return;
    }
    var start = JSON.parse(startEl.textContent);

    var map = L.map(mapEl).setView([start.lat, start.lng], start.zoom);
    L.tileLayer(
      "https://api.mapbox.com/styles/v1/{id}/tiles/{z}/{x}/{y}?access_token={accessToken}",
      {
        attribution:
          'Map data &copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors, Imagery © <a href="https://www.mapbox.com/">Mapbox</a>',
        maxZoom: 19,
        id: "mapbox/satellite-streets-v12",
        tileSize: 512,
        zoomOffset: -1,
        accessToken:
          "pk.eyJ1IjoiamltYm9lcmkiLCJhIjoiY2wxeWNwcDgyMGJkdTNscXJqNGg0aG5pZSJ9.6SfYYNY5tPWRyJjBWGdbvw",
      }
    ).addTo(map);

    var pin = null;

    function fillBoxes(latlng) {
      latBox.value = latlng.lat.toFixed(PLACES);
      lngBox.value = latlng.lng.toFixed(PLACES);
    }

    function placePin(latlng) {
      if (pin) {
        pin.setLatLng(latlng);
        return;
      }
      pin = L.marker(latlng, { draggable: true, title: "Apiary location" }).addTo(map);
      pin.on("dragend", function () {
        var at = pin.getLatLng().wrap();
        pin.setLatLng(at);
        fillBoxes(at);
      });
    }

    function pinAt(latlng) {
      latlng = latlng.wrap();
      placePin(latlng);
      fillBoxes(latlng);
    }

    if (start.pin) {
      placePin([start.lat, start.lng]);
    }

    map.on("click", function (e) {
      pinAt(e.latlng);
    });

    // Typed numbers move the pin, once both are sensible. 0, 0 is the
    // form's "no location", so it doesn't get a pin.
    function boxesChanged() {
      var lat = parseFloat(latBox.value);
      var lng = parseFloat(lngBox.value);
      if (isNaN(lat) || isNaN(lng) || Math.abs(lat) > 90 || Math.abs(lng) > 180) {
        return;
      }
      if (lat === 0 && lng === 0) {
        return;
      }
      placePin([lat, lng]);
      map.panTo([lat, lng]);
    }
    latBox.addEventListener("change", boxesChanged);
    lngBox.addEventListener("change", boxesChanged);

    // "Use my location": for setting up the apiary while standing in it.
    var hereBtn = document.getElementById("ap_map_here");
    var hereMsg = document.getElementById("ap_map_here_msg");
    if (hereBtn) {
      if (!navigator.geolocation) {
        hereBtn.hidden = true;
      } else {
        hereBtn.addEventListener("click", function () {
          hereMsg.textContent = "Finding your location...";
          navigator.geolocation.getCurrentPosition(
            function (pos) {
              var at = L.latLng(pos.coords.latitude, pos.coords.longitude);
              pinAt(at);
              map.setView(at, 18);
              hereMsg.textContent =
                "Pin placed at your location (to within about " +
                Math.round(pos.coords.accuracy) +
                " m). Drag it if it's not quite right.";
            },
            function () {
              hereMsg.textContent =
                "Your location isn't available. Check that the browser may use it, or click the map instead.";
            },
            { enableHighAccuracy: true, timeout: 15000 }
          );
        });
      }
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", setup);
  } else {
    setup();
  }
})();
