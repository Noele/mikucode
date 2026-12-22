from GUI.Events import events
from Tools.Registry import tool
from Helpers.Web import make_web_request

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


    http_request_response = make_web_request("https://en.wikipedia.org/w/api.php", params={"action": "query", "list": "search", "srsearch": query, "format": "json"},
                                             timeout=15, api_name="Wikipedia")
    if not http_request_response.OK:
        return http_request_response.content

    data = http_request_response.data

    if not isinstance(data, dict):
        return "Wikipedia returned malformed JSON data."

    if isinstance(data.get("error"), dict):
        return f"Wikipedia returned an error: {data['error'].get('info', 'no details')}"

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

    r = make_web_request("https://en.wikipedia.org/w/api.php", params={"action": "query", "prop": "extracts", "exintro": True, "explaintext": True,"titles": title, "format": "json"},
                         api_name="Wikipedia")

    if not r.OK:
        return r.content

    data = r.data

    if not isinstance(data, dict):
        return "Wikipedia returned malformed JSON data."

    if isinstance(data.get("error"), dict):
        return f"Wikipedia returned an error: {data['error'].get('info', 'no details')}"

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