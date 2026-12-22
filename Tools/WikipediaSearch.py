from DataTypes.HTTPRequestResponse import HTTPRequestResponse
import requests
from GUI.Events import events
from Tools.Registry import tool

STATUS_CODE_RESPONSES = {
                            429: "Error code 429, You are making too many requests for this tool.",
                            403: "Error code 403, You have been blocked from this tool",
                            500: "Error code 500, Internal server error within the tool",
                            503: "Error code 503, The tool is temporarily unavailable",
                            400: "Error code 400, The query was not accepted by the tool"
                         }

def _internal_http_request(url, params, headers) -> HTTPRequestResponse:
    """
    Handles a regular HTTP request usings Requests with exception handling
    :param url:
    :param params:
    :param headers:
    :return:
    """
    try:
        r = requests.get(url, params=params, headers=headers, timeout=10)
        return HTTPRequestResponse(OK=True, response=r)
    except requests.exceptions.ConnectionError:
        return HTTPRequestResponse(OK=False, content="Inform the user that their internet is likely down, and you're unable to make this search")
    except requests.exceptions.Timeout:
        return HTTPRequestResponse(OK=False, content="The request timed out, inform the user that their internet may be running slow or the site is down")
    except requests.exceptions.RequestException as e:
        return HTTPRequestResponse(OK=False, content=f"The request could not be fulfilled, inform the user to the best of you abilities as to why EXCEPTION: {e}")

@tool("Search wikipedia for a specific prompt", query="Search query")
def wikipedia_search(query) -> str:
    """
    LLM TOOL: Uses the wikipedia API to fetch a search query
    :param query: The search query
    :return: The response, either an error message for the LLM, or the data
    """
    events.tool.emit("Wikipedia Search", f"Searching wikipedia for {query}")
    if not query:
        return "Invalid query was supplied"

    HEADERS = {
        "User-Agent": "MikuCode/1.0 (Python requests)",
        "Accept": "application/json",
    }

    # step 1: find the matching article title
    r = _internal_http_request("https://en.wikipedia.org/w/api.php", params={"action": "query", "list": "search", "srsearch": query, "format": "json"}, headers=HEADERS)
    if not r.OK:
        return r.content

    r = r.response

    if r.status_code in STATUS_CODE_RESPONSES:
        return STATUS_CODE_RESPONSES[r.status_code]

    if r.status_code != 200:
        return "The status code of the request was not 200, inform the user that wikipedia may be down, or their internet may be having issues"

    try:
        data = r.json()
    except requests.exceptions.JSONDecodeError:
        return "Wikipedia returned invalid JSON data."

    if not isinstance(data, dict):
        return "Wikipedia returned malformed JSON data."

    if not isinstance(data.get("query"), dict):
        return "Wikipedia returned malformed query data."

    if not isinstance(data["query"].get("search"), list):
        return "Wikipedia returned malformed search results."

    hits = data["query"]["search"]
    if not hits:
        return f'No article found for "{query}"'

    if not isinstance(hits[0], dict):
        return "Wikipedia returned malformed search results."

    if not isinstance(hits[0].get("title"), str):
        return "Wikipedia returned an invalid article title."

    title = hits[0]["title"]

    r = _internal_http_request("https://en.wikipedia.org/w/api.php", params={
        "action": "query", "prop": "extracts", "exintro": True, "explaintext": True,
        "titles": title, "format": "json",
    }, headers=HEADERS)

    if not r.OK:
        return r.content

    r = r.response

    if r.status_code in STATUS_CODE_RESPONSES:
        return STATUS_CODE_RESPONSES[r.status_code]

    if r.status_code != 200:
        return "Wikipedia returned an unexpected HTTP status code."

    try:
        data = r.json()
    except requests.exceptions.JSONDecodeError:
        return "Wikipedia returned invalid JSON data."

    if not isinstance(data, dict):
        return "Wikipedia returned malformed JSON data."

    if not isinstance(data.get("query"), dict):
        return "Wikipedia returned malformed query data."

    if not isinstance(data["query"].get("pages"), dict):
        return "Wikipedia returned malformed page data."

    pages = data["query"]["pages"]

    if not pages:
        return f'No article content found for "{title}"'

    page = next(iter(pages.values()))

    if not isinstance(page, dict):
        return "Wikipedia returned malformed page data."

    if not isinstance(page.get("extract"), str):
        return "Wikipedia returned malformed article content."

    if not page["extract"].strip():
        return f'The "{title}" article has no intro text'

    return page["extract"]