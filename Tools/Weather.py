import requests
from GUI.Events import events
from Tools.Registry import tool
WEATHER_CODES = {
    0: "clear sky", 1: "mostly clear", 2: "partly cloudy", 3: "overcast",
    45: "fog", 48: "freezing fog",
    51: "light drizzle", 53: "drizzle", 55: "heavy drizzle",
    56: "light freezing drizzle", 57: "heavy freezing drizzle",
    61: "light rain", 63: "rain", 65: "heavy rain",
    66: "light freezing rain", 67: "heavy freezing rain",
    71: "light snow", 73: "snow", 75: "heavy snow", 77: "snow grains",
    80: "light showers", 81: "showers", 82: "violent showers",
    85: "light snow showers", 86: "heavy snow showers",
    95: "thunderstorm", 96: "thunderstorm with light hail", 99: "thunderstorm with heavy hail",
}

@tool("Gets the Longitude and Latitude of places that match the search query, used mainly for the get_weather tool", place_name="The town or village on its own, without the county or country, e.g. St Andrews")
def get_long_lat(place_name:str) -> str:
    """
    Gets a list of Longitude and Latitudes with the place they're from, from a given query
    :param place_name: The place to search
    :return: a list of Longitude and Latitude with place names that match the search query
    """
    events.tool.emit("Get Long Lat", f"Getting the Longitude and Latitudes for {place_name}")
    try:
        r = requests.get(f"https://geocoding-api.open-meteo.com/v1/search", params={"name": place_name, "count": 10}, timeout=15)
    except requests.exceptions.Timeout:
        return "Weather website timed out trying to access weather data"
    except requests.exceptions.ConnectionError:
        return "Could not connect to the weather website, inform the user that their internet is likely down"

    if r.status_code != 200:
        return "The status code of the request was not 200, inform the user that the weather website may be down, or their internet may be having issues"

    try:
        data = r.json()
    except requests.exceptions.JSONDecodeError:
        return "The weather website returned invalid JSON data."

    if not isinstance(data, dict):
        return "The weather website returned malformed JSON data."

    if not isinstance(data.get("results"), list) or len(data["results"]) == 0:
        return f"The weather website returned no results for {place_name}"

    output = ""
    for result in data["results"]:
        if not isinstance(result, dict): continue
        if not "name" in result or not "latitude" in result or not "longitude" in result or not "country" in result: continue
        output += f"\nPlace: {result["name"]}"
        if "admin1" in result:
            output += f" {result["admin1"]}"
        if "admin2" in result:
            output += f" {result["admin2"]}"

        output += f" {result["country"]} - Latitude: {result["latitude"]} - Longitude: {result["longitude"]}"

    if output == "":
        return f"The weather website returned no results for {place_name}"
    return output


@tool("Gets the weather from a particular Longitude and Latitude, use the get_long_lat tool for this", long="The Longitude of the place to get the weather of, example \"115.8614\"", lat="The Latitude of the place to get the weather of, example \"-31.95224\"")
def get_weather(long:str, lat:str) -> str:
    """
    Gets the Temperature, humidity and wind speed of a given Longitude and Latitude
    :param long: The Longitude to search
    :param lat: The Latitude to search
    :return str: The Temperature, humidity and Wind speed of the place
    """
    events.tool.emit("Get Weather", f"Getting the weather for {long}, {lat}")
    try:
        r = requests.get(f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={long}&current=temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,wind_gusts_10m,weather_code&wind_speed_unit=mph&timezone=Europe/London", timeout=15)
    except requests.exceptions.Timeout:
        return "Weather website timed out trying to access weather data"
    except requests.exceptions.ConnectionError:
        return "Could not connect to the weather website, inform the user that their internet is likely down"

    if r.status_code != 200:
        return "The status code of the request was not 200, inform the user that the weather website may be down, or their internet may be having issues"

    try:
        data = r.json()
    except requests.exceptions.JSONDecodeError:
        return "The weather website returned invalid JSON data."

    if not isinstance(data, dict):
            return "The weather website returned malformed JSON data."

    if not isinstance(data.get("current_units"), dict):
        return "The weather website returned malformed search results."

    current_units = data["current_units"]

    if not "temperature_2m" in current_units or not "relative_humidity_2m" in current_units or not "wind_speed_10m" in current_units:
        return "The weather website returned malformed search results."

    if not isinstance(data.get("current"), dict):
        return "The weather website returned malformed search results."

    current = data["current"]

    if not "temperature_2m" in current or not "relative_humidity_2m" in current or not "wind_speed_10m" in current or not "weather_code" in current:
        return "The weather website returned malformed search results."

    output = f"The temperature is {current['temperature_2m']}{current_units['temperature_2m']} with a humidity of {current['relative_humidity_2m']}{current_units['relative_humidity_2m']} and a wind speed of {current['wind_speed_10m']}{current_units['wind_speed_10m']}"
    if current["weather_code"] in WEATHER_CODES:
        output += f", the weather condition is currently: {WEATHER_CODES[current["weather_code"]]}"

    return output

