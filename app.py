from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import requests
from flask import Flask, jsonify, render_template

app = Flask(__name__, static_folder="static", template_folder="templates")

ORLANDO_LAT = 28.4177
ORLANDO_LON = -81.5812
WEATHER_CACHE = None


def _first_weekday_on_or_after(date_obj, weekday):
    days_ahead = (weekday - date_obj.weekday()) % 7
    return date_obj + timedelta(days=days_ahead)


def _orlando_now_fallback_from_utc():
    """Fallback Eastern time calculation when IANA tzdata is unavailable.

    Uses US DST rules (2007+):
    - starts 2nd Sunday in March at 02:00 local (07:00 UTC)
    - ends 1st Sunday in November at 02:00 local (06:00 UTC)
    """
    now_utc = datetime.utcnow()
    year = now_utc.year

    march_1 = datetime(year, 3, 1)
    second_sunday_march = _first_weekday_on_or_after(march_1, 6) + timedelta(days=7)
    dst_start_utc = datetime(year, 3, second_sunday_march.day, 7, 0, 0)

    nov_1 = datetime(year, 11, 1)
    first_sunday_nov = _first_weekday_on_or_after(nov_1, 6)
    dst_end_utc = datetime(year, 11, first_sunday_nov.day, 6, 0, 0)

    is_dst = dst_start_utc <= now_utc < dst_end_utc
    utc_offset_hours = -4 if is_dst else -5
    return now_utc + timedelta(hours=utc_offset_hours)


def get_orlando_now():
    try:
        return datetime.now(ZoneInfo("America/New_York"))
    except ZoneInfoNotFoundError:
        return _orlando_now_fallback_from_utc()


def get_weather_display(code, is_day):
    """Return synced weather text + visual settings from one mapping path."""
    day = int(is_day) == 1

    if code in {0, 1}:
        condition_key = "clear"
    elif code == 2:
        condition_key = "partly_cloudy"
    elif code == 3:
        condition_key = "cloudy"
    elif code in {45, 48}:
        condition_key = "fog"
    elif code in {51, 56, 61, 66, 80}:
        condition_key = "light_rain"
    elif code in {53, 55, 57, 63, 65, 67, 81, 82}:
        condition_key = "rain"
    elif code in {95, 96, 99}:
        condition_key = "thunderstorms"
    elif code in {71, 73, 75, 77, 85, 86}:
        condition_key = "snow"
    else:
        condition_key = "cloudy"

    condition_map = {
        "clear": "Sunny" if day else "Clear Night",
        "partly_cloudy": "Partly Cloudy" if day else "Partly Cloudy Night",
        "cloudy": "Cloudy" if day else "Cloudy Night",
        "fog": "Fog" if day else "Foggy Night",
        "light_rain": "Light Rain",
        "rain": "Rain",
        "thunderstorms": "Thunderstorms",
        "snow": "Snow",
    }

    background_by_key = {
        "clear": "sunny_castle.png" if day else "night_castle.png",
        "partly_cloudy": "sunny_castle.png" if day else "night_castle.png",
        "cloudy": "cloudy_castle.png" if day else "night_castle.png",
        "fog": "cloudy_castle.png" if day else "night_castle.png",
        "light_rain": "rainy_castle.png",
        "rain": "rainy_castle.png",
        "thunderstorms": "rainy_castle.png",
        "snow": "cloudy_castle.png",
    }

    icon_by_key = {
        "clear": "sun.png",
        "partly_cloudy": "cloudy.png",
        "cloudy": "cloudy.png",
        "fog": "cloudy.png",
        "light_rain": "rain.png",
        "rain": "rain.png",
        "thunderstorms": "rain.png",
        "snow": "cloudy.png",
    }

    return {
        "condition": condition_map[condition_key],
        "background_image": background_by_key[condition_key],
        "icon": icon_by_key[condition_key],
        "show_cloud_overlay": condition_key in {"partly_cloudy", "cloudy", "fog"},
        "show_rain_overlay": condition_key in {"light_rain", "rain", "thunderstorms"},
    }


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/time")
def api_time():
    ny_time = get_orlando_now()
    return jsonify({
        "date": f"{ny_time.strftime('%B')} {ny_time.day}, {ny_time.year}",
        "weekday": ny_time.strftime("%A")
    })


@app.route("/api/weather")
def api_weather():
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": ORLANDO_LAT,
        "longitude": ORLANDO_LON,
        "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code,is_day",
        "daily": "sunrise,sunset",
        "forecast_days": 1,
        "temperature_unit": "fahrenheit",
        "wind_speed_unit": "mph",
        "timezone": "America/New_York",
    }

    try:
        response = requests.get(url, params=params, timeout=8)
        response.raise_for_status()
        payload = response.json()
        current = payload.get("current", {})

        temperature = current.get("temperature_2m")
        humidity = current.get("relative_humidity_2m")
        wind_speed = current.get("wind_speed_10m")
        weather_code = current.get("weather_code")
        is_day = current.get("is_day")
        daily = payload.get("daily", {})
        sunrise_values = daily.get("sunrise") or []
        sunset_values = daily.get("sunset") or []
        sunrise = sunrise_values[0] if sunrise_values else ""
        sunset = sunset_values[0] if sunset_values else ""

        if None in {temperature, humidity, wind_speed, weather_code}:
            raise ValueError("Missing fields in Open-Meteo response")

        weather_display = get_weather_display(
            int(weather_code),
            int(is_day) if is_day is not None else 1,
        )

        return jsonify({
            "condition": weather_display["condition"],
            "temperature": f"{round(float(temperature))}°F",
            "humidity": f"{round(float(humidity))}%",
            "wind_speed": f"{round(float(wind_speed))} mph",
            "is_day": int(is_day) if is_day is not None else None,
            "background_image": weather_display["background_image"],
            "icon": weather_display["icon"],
            "show_cloud_overlay": weather_display["show_cloud_overlay"],
            "show_rain_overlay": weather_display["show_rain_overlay"],
            "sunrise": sunrise,
            "sunset": sunset,
            "error": "",
        })
    except Exception as exc:
        return jsonify({
            "condition": "Offline",
            "temperature": "Offline",
            "humidity": "Offline",
            "wind_speed": "Offline",
            "is_day": None,
            "background_image": "cloudy_castle.png",
            "icon": "cloudy.png",
            "show_cloud_overlay": False,
            "show_rain_overlay": False,
            "sunrise": "",
            "sunset": "",
            "error": str(exc),
        }), 502


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)