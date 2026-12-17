import requests
import streamlit as st

from geopy.geocoders import Nominatim
from datetime import datetime, timezone, timedelta
from components.secrets_utils import get_secret

WMO_WEATHER_CODES = {
    0: "clear sky",
    1: "mainly clear",
    2: "partly cloudy",
    3: "overcast clouds",
    45: "fog",
    48: "depositing rime fog",
    51: "light drizzle",
    53: "moderate drizzle",
    55: "dense drizzle",
    61: "light rain",
    63: "moderate rain",
    65: "heavy rain",
    71: "light snow",
    73: "moderate snow",
    75: "heavy snow",
    80: "rain showers",
    81: "moderate rain showers",
    82: "violent rain showers",
    95: "thunderstorm",
}


def _get_openweather_key() -> str | None:
    return get_secret("OPENWEATHER_API_KEY")


def _open_meteo_fetch(lat: float, lon: float) -> dict:
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,surface_pressure,cloud_cover,wind_speed_10m,weather_code",
        "hourly": "temperature_2m,relative_humidity_2m,surface_pressure,cloud_cover,wind_speed_10m,visibility,precipitation_probability,weather_code",
        "daily": "sunrise,sunset",
        "wind_speed_unit": "ms",
        "timezone": "auto",
        "forecast_days": 7,
    }
    response = requests.get(url, params=params, timeout=10)
    response.raise_for_status()
    return response.json()


def _parse_iso_in_tz(ts: str, tz: timezone) -> datetime:
    dt = datetime.fromisoformat(ts)
    return dt.replace(tzinfo=tz) if dt.tzinfo is None else dt.astimezone(tz)


def _get_weather_open_meteo(lat: float, lon: float) -> dict:
    data = _open_meteo_fetch(lat, lon)
    timezone_offset = int(data.get("utc_offset_seconds", 0))
    location_timezone = timezone(timedelta(seconds=timezone_offset))
    current = data["current"]
    daily = data.get("daily", {})

    sunrise_list = daily.get("sunrise") or []
    sunset_list = daily.get("sunset") or []
    now_local = datetime.now(location_timezone)
    sunrise = _parse_iso_in_tz(sunrise_list[0], location_timezone) if sunrise_list else now_local.replace(hour=6, minute=0)
    sunset = _parse_iso_in_tz(sunset_list[0], location_timezone) if sunset_list else now_local.replace(hour=18, minute=0)

    hourly_vis = (data.get("hourly", {}).get("visibility") or [10000])[0]
    code = int(current.get("weather_code", 0))

    return {
        "temperature": current["temperature_2m"],
        "humidity": current["relative_humidity_2m"],
        "pressure": current["surface_pressure"],
        "cloud_cover": current["cloud_cover"],
        "wind_speed": current["wind_speed_10m"],
        "visibility": (hourly_vis or 10000) / 1000,
        "weather_description": WMO_WEATHER_CODES.get(code, "clear sky"),
        "sunrise": sunrise,
        "sunset": sunset,
        "timezone_offset": timezone_offset,
    }


def _get_forecast_open_meteo(lat: float, lon: float, target_datetime: datetime) -> dict:
    data = _open_meteo_fetch(lat, lon)
    timezone_offset = int(data.get("utc_offset_seconds", 0))
    location_timezone = timezone(timedelta(seconds=timezone_offset))

    if target_datetime.tzinfo is None:
        target_datetime = target_datetime.replace(tzinfo=location_timezone)
    else:
        target_datetime = target_datetime.astimezone(location_timezone)

    hourly = data["hourly"]
    times = hourly["time"]
    best_idx = 0
    smallest_difference = None

    for idx, ts in enumerate(times):
        forecast_local = _parse_iso_in_tz(ts, location_timezone)
        diff = abs(forecast_local - target_datetime)
        if smallest_difference is None or diff < smallest_difference:
            smallest_difference = diff
            best_idx = idx

    forecast_local = _parse_iso_in_tz(times[best_idx], location_timezone)
    forecast_utc = forecast_local.astimezone(timezone.utc)

    daily = data.get("daily", {})
    sunrise_list = daily.get("sunrise") or []
    sunset_list = daily.get("sunset") or []
    sunrise = _parse_iso_in_tz(sunrise_list[0], location_timezone) if sunrise_list else forecast_local.replace(hour=6, minute=0)
    sunset = _parse_iso_in_tz(sunset_list[0], location_timezone) if sunset_list else forecast_local.replace(hour=18, minute=0)

    vis_m = (hourly.get("visibility") or [10000])[best_idx]
    pop = (hourly.get("precipitation_probability") or [0])[best_idx]
    code = int((hourly.get("weather_code") or [0])[best_idx])

    return {
        "temperature": hourly["temperature_2m"][best_idx],
        "humidity": hourly["relative_humidity_2m"][best_idx],
        "pressure": hourly["surface_pressure"][best_idx],
        "cloud_cover": hourly["cloud_cover"][best_idx],
        "wind_speed": hourly["wind_speed_10m"][best_idx],
        "visibility": (vis_m if vis_m is not None else 10000) / 1000,
        "weather_description": WMO_WEATHER_CODES.get(code, "clear sky"),
        "precipitation_probability": pop if pop is not None else 0,
        "forecast_time": forecast_local.strftime("%Y-%m-%d %H:%M"),
        "forecast_time_utc": forecast_utc.strftime("%Y-%m-%d %H:%M UTC"),
        "forecast_difference_minutes": round(smallest_difference.total_seconds() / 60, 1),
        "sunrise": sunrise,
        "sunset": sunset,
        "timezone_offset": timezone_offset,
    }


# ---------------------------------------------------------
# Geocoder
# ---------------------------------------------------------

geolocator = Nominatim(
    user_agent="ai_observation_planner"
)


@st.cache_data(ttl=3600)
def get_coordinates(location):
    """
    Convert a location name to latitude and longitude using Open-Meteo,
    OpenWeatherMap Geo API (if configured), and Nominatim as fallbacks.
    """
    query = str(location or "").strip()
    if not query:
        raise ValueError("Please enter a valid location name.")

    # 1. Open-Meteo Geocoding (cloud-friendly, no API key or strict IP blocks)
    try:
        resp = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": query, "count": 1, "language": "en", "format": "json"},
            timeout=8,
        )
        if resp.ok:
            results = resp.json().get("results") or []
            if results:
                return float(results[0]["latitude"]), float(results[0]["longitude"])
    except Exception:
        pass

    # 2. OpenWeatherMap Geocoding API (if key configured)
    ow_key = _get_openweather_key()
    if ow_key:
        try:
            resp = requests.get(
                "https://api.openweathermap.org/geo/1.0/direct",
                params={"q": query, "limit": 1, "appid": ow_key},
                timeout=8,
            )
            if resp.ok:
                results = resp.json() or []
                if results:
                    return float(results[0]["lat"]), float(results[0]["lon"])
        except Exception:
            pass

    # 3. Nominatim fallback (may rate-limit shared cloud IPs with 429/629)
    try:
        place = geolocator.geocode(query, timeout=8)
        if place is not None:
            return place.latitude, place.longitude
    except Exception:
        pass

    raise ValueError(f"Location not found: {query}. Try entering a city name like 'Bhubaneswar' or 'New Delhi'.")


# ---------------------------------------------------------
# Current Weather
# ---------------------------------------------------------

@st.cache_data(ttl=300)
def get_weather(lat, lon):
    """
    Get current weather from OpenWeatherMap, or Open-Meteo if OPENWEATHER_API_KEY is unset.
    """
    api_key = _get_openweather_key()
    if not api_key:
        return _get_weather_open_meteo(lat, lon)

    url = "https://api.openweathermap.org/data/2.5/weather"

    params = {
        "lat": lat,
        "lon": lon,
        "appid": api_key,
        "units": "metric"
    }

    response = requests.get(
        url,
        params=params,
        timeout=10
    )

    response.raise_for_status()

    data = response.json()

    if "main" not in data:
        raise Exception(f"Weather API Error: {data}")

    # OpenWeather timezone offset in seconds
    timezone_offset = data.get("timezone", 0)

    location_timezone = timezone(
        timedelta(seconds=timezone_offset)
    )

    return {
        "temperature": data["main"]["temp"],
        "humidity": data["main"]["humidity"],
        "pressure": data["main"]["pressure"],

        "cloud_cover": data["clouds"]["all"],

        # OpenWeather gives wind speed in m/s
        "wind_speed": data["wind"]["speed"],

        # Convert meters to kilometers
        "visibility": data.get("visibility", 10000) / 1000,

        "weather_description": data["weather"][0]["description"],

        "sunrise": datetime.fromtimestamp(
            data["sys"]["sunrise"],
            tz=timezone.utc
        ).astimezone(location_timezone),

        "sunset": datetime.fromtimestamp(
            data["sys"]["sunset"],
            tz=timezone.utc
        ).astimezone(location_timezone),

        "timezone_offset": timezone_offset,
    }


# ---------------------------------------------------------
# Forecast Weather
# ---------------------------------------------------------

@st.cache_data(ttl=300)
def get_forecast_weather(lat, lon, target_datetime):
    """
    Get the weather forecast nearest to the selected observation date and time.
    Uses OpenWeatherMap when OPENWEATHER_API_KEY is configured, otherwise Open-Meteo.
    """
    api_key = _get_openweather_key()
    if not api_key:
        return _get_forecast_open_meteo(lat, lon, target_datetime)

    url = "https://api.openweathermap.org/data/2.5/forecast"

    params = {
        "lat": lat,
        "lon": lon,
        "appid": api_key,
        "units": "metric"
    }

    response = requests.get(
        url,
        params=params,
        timeout=10
    )

    response.raise_for_status()

    data = response.json()

    if "list" not in data:
        raise Exception(f"Forecast API Error: {data}")

    # -----------------------------------------------------
    # Get location timezone from OpenWeather
    # -----------------------------------------------------

    timezone_offset = data["city"].get("timezone", 0)

    location_timezone = timezone(
        timedelta(seconds=timezone_offset)
    )

    # -----------------------------------------------------
    # Make target_datetime timezone-aware
    # -----------------------------------------------------

    if target_datetime.tzinfo is None:

        # The Streamlit-selected time is assumed
        # to be local time at the observation location.
        target_datetime = target_datetime.replace(
            tzinfo=location_timezone
        )

    else:
        target_datetime = target_datetime.astimezone(
            location_timezone
        )

    # -----------------------------------------------------
    # Find nearest forecast
    # -----------------------------------------------------

    nearest = None
    smallest_difference = None

    for item in data["list"]:

        # OpenWeather dt is Unix timestamp in UTC
        forecast_utc = datetime.fromtimestamp(
            item["dt"],
            tz=timezone.utc
        )

        # Convert forecast to local observation timezone
        forecast_local = forecast_utc.astimezone(
            location_timezone
        )

        difference = abs(
            forecast_local - target_datetime
        )

        if (
            smallest_difference is None
            or difference < smallest_difference
        ):
            smallest_difference = difference
            nearest = item

    if nearest is None:
        raise Exception(
            "No forecast available for the selected date/time."
        )

    # -----------------------------------------------------
    # Convert selected forecast timestamp
    # -----------------------------------------------------

    forecast_utc = datetime.fromtimestamp(
        nearest["dt"],
        tz=timezone.utc
    )

    forecast_local = forecast_utc.astimezone(
        location_timezone
    )

    # -----------------------------------------------------
    # Sunrise / Sunset
    # -----------------------------------------------------

    sunrise = datetime.fromtimestamp(
        data["city"]["sunrise"],
        tz=timezone.utc
    ).astimezone(location_timezone)

    sunset = datetime.fromtimestamp(
        data["city"]["sunset"],
        tz=timezone.utc
    ).astimezone(location_timezone)

    # -----------------------------------------------------
    # Return weather data
    # -----------------------------------------------------

    return {

        # Temperature in Celsius
        "temperature": nearest["main"]["temp"],

        # Relative humidity %
        "humidity": nearest["main"]["humidity"],

        # Atmospheric pressure hPa
        "pressure": nearest["main"]["pressure"],

        # Cloud cover %
        "cloud_cover": nearest["clouds"]["all"],

        # Wind speed in m/s
        "wind_speed": nearest["wind"]["speed"],

        # Visibility converted from meters to km
        "visibility": nearest.get(
            "visibility",
            10000
        ) / 1000,

        # Weather condition
        "weather_description": nearest["weather"][0][
            "description"
        ],

        # Probability of precipitation %
        "precipitation_probability": nearest.get(
            "pop",
            0
        ) * 100,

        # Local forecast time actually used
        "forecast_time": forecast_local.strftime(
            "%Y-%m-%d %H:%M"
        ),

        # UTC forecast time
        "forecast_time_utc": forecast_utc.strftime(
            "%Y-%m-%d %H:%M UTC"
        ),

        # How far the selected time was from the
        # available OpenWeather forecast
        "forecast_difference_minutes": round(
            smallest_difference.total_seconds() / 60,
            1
        ),

        "sunrise": sunrise,

        "sunset": sunset,

        "timezone_offset": timezone_offset,
    }
