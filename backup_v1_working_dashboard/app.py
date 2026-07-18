from datetime import datetime
from zoneinfo import ZoneInfo

import requests
from flask import Flask, jsonify, render_template

app = Flask(__name__, static_folder="static", template_folder="templates")

ORLANDO_LAT = 28.4177
ORLANDO_LON = -81.5812
WEATHER_CACHE = None


def get_weather_condition(code):
    if code == 0:
        return "Sunny"
    if code in {1, 2, 3}:
        return "Cloudy"
    if code in {45, 48}:
        return "Fog"
    if code in {51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82}:
        return "Rain"
    if code in {71, 73, 75, 77, 85, 86}:
        return "Snow"
    if code in {95, 96, 99}:
        return "Storm"
    return "Cloudy"


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/time")
def api_time():
    ny_time = datetime.now(ZoneInfo("America/New_York"))
    return jsonify({
        "date": f"{ny_time.strftime('%B')} {ny_time.day}, {ny_time.year}",
        "weekday": ny_time.strftime("%A")
    })


@app.route("/api/weather")
def api_weather():
    return jsonify({
        "condition": "Sunny",
        "temperature": "84°F",
        "humidity": "72%",
        "wind_speed": "8 mph",
        "error": ""
    })


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)