import json
import math
from datetime import datetime, timezone
from flask import Flask, request, render_template_string

app = Flask(__name__)

DHAKA_BOUNDS = {
    "min_lat": 23.65,
    "max_lat": 23.95,
    "min_lon": 90.25,
    "max_lon": 90.55,
}
DHAKA_CENTER = (23.8103, 90.4125)


def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def classify_dhaka(lat, lon):
    inside = (
        DHAKA_BOUNDS["min_lat"] <= lat <= DHAKA_BOUNDS["max_lat"]
        and DHAKA_BOUNDS["min_lon"] <= lon <= DHAKA_BOUNDS["max_lon"]
    )
    dist_km = round(haversine_km(lat, lon, DHAKA_CENTER[0], DHAKA_CENTER[1]), 1)
    if inside:
        return "Inside Dhaka", dist_km
    return "Dhakar Bahire (Outside Dhaka)", dist_km


HTML = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Dhaka Location Check</title>
  <style>
    body { font-family: Arial, sans-serif; max-width: 460px; margin: 40px auto; padding: 16px; }
    label { display: block; margin-top: 12px; font-weight: bold; }
    input { width: 100%; padding: 10px; margin-top: 6px; box-sizing: border-box; }
    button { margin-top: 16px; width: 100%; padding: 12px; font-size: 16px; cursor: pointer; }
    .box { margin-top: 18px; padding: 12px; border: 1px solid #ccc; border-radius: 6px; }
  </style>
</head>
<body>
  <h2>Location & Info Submit</h2>
  <form id="locForm">
    <label for="name">Name</label>
    <input id="name" name="name" type="text" required placeholder="Apnar nam likhun">

    <label for="email">Gmail</label>
    <input id="email" name="email" type="email" required placeholder="example@gmail.com">

    <button type="submit">Give Permission & Submit</button>
  </form>

  <div id="result" class="box" style="display:none;"></div>

  <script>
    const form = document.getElementById("locForm");
    const resultBox = document.getElementById("result");

    function showMsg(html) {
      resultBox.style.display = "block";
      resultBox.innerHTML = html;
    }

    form.addEventListener("submit", (e) => {
      e.preventDefault();

      const name = document.getElementById("name").value.trim();
      const email = document.getElementById("email").value.trim().toLowerCase();

      if (!email.endsWith("@gmail.com")) {
        showMsg("<b>Error:</b> Doya kore valid <b>@gmail.com</b> address din.");
        return;
      }

      if (!navigator.geolocation) {
        showMsg("<b>Error:</b> Ei browser location support kore na.");
        return;
      }

      showMsg("Location permission chaowa hocche...");

      navigator.geolocation.getCurrentPosition(
        async (pos) => {
          const payload = {
            name: name,
            email: email,
            lat: pos.coords.latitude,
            lon: pos.coords.longitude,
            accuracy: pos.coords.accuracy
          };

          const res = await fetch("/submit", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
          });

          const data = await res.json();
          if (!res.ok) {
            showMsg("<b>Error:</b> " + (data.error || "Submit hoyni"));
            return;
          }

          showMsg(`
            <b>Submitted!</b><br>
            Name: ${data.name}<br>
            Gmail: ${data.email}<br>
            Status: <b>${data.status}</b> (~${data.distance_from_center_km} km from center)<br>
            Accuracy: ±${Math.round(data.accuracy)} m<br>
            <a href="${data.maps_link}" target="_blank">Open in Google Maps</a>
          `);
        },
        (err) => {
          showMsg("<b>Location Error:</b> " + err.message);
        },
        { enableHighAccuracy: true, timeout: 15000 }
      );
    });
  </script>
</body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(HTML)


@app.route("/submit", methods=["POST"])
def submit():
    data = request.get_json(force=True) or {}
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()

    if not name or not email.endswith("@gmail.com"):
        return {"error": "Name ebong valid @gmail.com lagbe."}, 400

    try:
        lat = float(data["lat"])
        lon = float(data["lon"])
        accuracy = float(data.get("accuracy", 0))
    except (KeyError, TypeError, ValueError):
        return {"error": "Valid location coordinates lagbe."}, 400

    status, dist_km = classify_dhaka(lat, lon)
    maps_link = f"https://www.google.com/maps?q={lat},{lon}"

    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "name": name,
        "email": email,
        "status": status,
        "distance_from_center_km": dist_km,
        "lat": lat,
        "lon": lon,
        "accuracy": accuracy,
        "maps_link": maps_link,
    }

    with open("submissions.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

    print("SAVED:", record)
    return {"ok": True, **record}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
