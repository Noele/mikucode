from DataTypes.HTTPRequestResponse import HTTPRequestResponse
import requests

STATUS_CODE_RESPONSES = {
                            429: "Error code 429, You are making too many requests for this tool.",
                            403: "Error code 403, You have been blocked from this tool",
                            500: "Error code 500, Internal server error within the tool",
                            503: "Error code 503, The tool is temporarily unavailable",
                            400: "Error code 400, The query was not accepted by the tool",
                            404: "Error code 404, Page not found, query was likely not in the api, or malformed"
                         }

HEADERS = {
    "User-Agent": "MikuCode/1.0 (Python requests)",
    "Accept": "application/json",
}

def make_web_request(url:str, params=None, timeout:int = 15, api_name:str = "", status_messages=None) -> HTTPRequestResponse:
    """
    Makes a safe web request and handles common errors
    :return:
    """
    if params is None:
        params = {}

    if api_name == "":
        api_name = "API"

    if not isinstance(url, str) or not url.strip():
        return HTTPRequestResponse(OK=False, content="Url cannot be empty")

    try:
        r = requests.get(url, params, timeout=timeout, headers=HEADERS)
    except requests.exceptions.Timeout:
        return HTTPRequestResponse(OK=False, content=f"{api_name} timed out")
    except requests.exceptions.ConnectionError:
        return HTTPRequestResponse(OK=False, content=f"Could not connect to {api_name}, inform the user that their internet is likely down")
    except requests.exceptions.RequestException as e:
        return HTTPRequestResponse(OK=False, content=f"Error, could not open the page: {e}")

    if status_messages and r.status_code in status_messages:
        return HTTPRequestResponse(OK=False, content=status_messages[r.status_code])

    if r.status_code in STATUS_CODE_RESPONSES:
        return HTTPRequestResponse(OK=False, content=STATUS_CODE_RESPONSES[r.status_code])

    if r.status_code != 200:
        return HTTPRequestResponse(OK=False, content=f"The status code of the request was not 200, inform the user that {api_name} may be down, or their internet may be having issues")

    try:
        data = r.json()
    except requests.exceptions.JSONDecodeError:
        return HTTPRequestResponse(OK=False, content=f"{api_name} returned invalid JSON data.")

    return HTTPRequestResponse(OK=True, response=r, data=data)