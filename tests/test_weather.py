import pytest
import requests
import app as app_module
from app import app


@pytest.mark.parametrize(
    "weather_code,expected_condition,expected_background,expected_clouds,expected_rain",
    [
        (0, "Clear Night", "night_castle.png", False, False),
        (2, "Partly Cloudy Night", "night_castle.png", True, False),
        (3, "Cloudy Night", "night_castle.png", True, False),
        (45, "Foggy Night", "night_castle.png", True, False),
    ],
)
def test_weather_display_nighttime_mapping(
    weather_code,
    expected_condition,
    expected_background,
    expected_clouds,
    expected_rain,
):
    display = app_module.get_weather_display(weather_code, is_day=0)

    assert display["condition"] == expected_condition
    assert display["background_image"] == expected_background
    assert display["show_cloud_overlay"] is expected_clouds
    assert display["show_rain_overlay"] is expected_rain


def test_weather_display_clear_switches_to_clear_night_when_not_day():
    daytime = app_module.get_weather_display(0, is_day=1)
    nighttime = app_module.get_weather_display(0, is_day=0)

    assert daytime["condition"] == "Sunny"
    assert nighttime["condition"] == "Clear Night"
    assert nighttime["condition"] != "Sunny"


@pytest.mark.parametrize("weather_code", [61, 63, 95, 71])
def test_weather_display_precipitation_text_same_day_and_night(weather_code):
    day_display = app_module.get_weather_display(weather_code, is_day=1)
    night_display = app_module.get_weather_display(weather_code, is_day=0)

    assert day_display["condition"] == night_display["condition"]


@pytest.mark.parametrize("weather_code", [61, 63, 95])
def test_weather_display_rain_and_thunder_use_rain_background(weather_code):
    display = app_module.get_weather_display(weather_code, is_day=0)
    assert display["background_image"] == "rainy_castle.png"
    assert display["show_rain_overlay"] is True


@pytest.fixture(autouse=True)
def reset_weather_cache():
    app_module.WEATHER_CACHE = None
    yield
    app_module.WEATHER_CACHE = None


@pytest.fixture()
def client():
    app.config.update(TESTING=True)
    with app.test_client() as client:
        yield client


def test_weather_api_returns_expected_fields(client, monkeypatch):
    sample_payload = {
        "current": {
            "temperature_2m": 76.0,
            "relative_humidity_2m": 70,
            "wind_speed_10m": 5.0,
            "weather_code": 0,
            "is_day": 0,
        },
        "daily": {
            "sunrise": ["2026-07-15T06:30"],
            "sunset": ["2026-07-15T20:15"],
        },
    }

    class DummyResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return sample_payload

    monkeypatch.setattr(app_module.requests, 'get', lambda *args, **kwargs: DummyResponse())

    response = client.get('/api/weather')
    assert response.status_code == 200
    payload = response.get_json()
    assert {
        'condition',
        'temperature',
        'humidity',
        'wind_speed',
        'background_image',
        'icon',
        'show_cloud_overlay',
        'show_rain_overlay',
        'error',
    } <= payload.keys()
    assert isinstance(payload['condition'], str)
    assert payload['condition']
    assert payload['condition'] == 'Clear Night'
    assert payload['temperature'].endswith('°F')
    assert payload['humidity'].endswith('%')
    assert payload['wind_speed'].endswith(' mph')
    assert payload['background_image'] == 'night_castle.png'
    assert payload['icon'] == 'sun.png'
    assert payload['show_cloud_overlay'] is False
    assert payload['show_rain_overlay'] is False
    assert payload['error'] == ''


def test_weather_api_includes_error_message_on_failure(client, monkeypatch):
    def raise_request_error(*args, **kwargs):
        raise requests.RequestException('network down')

    monkeypatch.setattr(app_module.requests, 'get', raise_request_error)

    response = client.get('/api/weather')
    assert response.status_code == 502
    payload = response.get_json()
    assert payload['condition'] == 'Offline'
    assert payload['temperature'] == 'Offline'
    assert payload['humidity'] == 'Offline'
    assert payload['wind_speed'] == 'Offline'
    assert payload['error']
