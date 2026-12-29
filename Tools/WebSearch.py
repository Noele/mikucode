import trafilatura
from ddgs import DDGS
from ddgs.exceptions import DDGSException
import requests
from GUI.Events import events
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) MikuCode/1.0"}
MAX_CHARS = 4000
from DataTypes.ToolResponse import ToolResponse
from Tools.Registry import tool

@tool("Search the web for a specific query, use read_web_page to visit urls if required", query="Search query")
def web_search(query:str) -> ToolResponse:
    """
    Searches the web from a given prompt using ddgs
    :param query: The search term (ex. "What is mikucode?")
    :return:
    """
    events.tool.emit("Web Search", f"Searching the web for: {query}")
    try:
        results = DDGS().text(query, region="uk-en", max_results=5)
    except DDGSException as e:
        return ToolResponse(message=f"Search failed: {e}")

    sb = ""
    for i, result in enumerate(results, start=1):
        sb += f"{i}. {result['title']}\n"
        sb += f"   {result['href']}"
        sb += f"   {result['body']}\n"

    if sb == "":
        return ToolResponse(message=f"No results for {query}")
    return ToolResponse(message=sb)

@tool("Reads a web page from a url, use web_search tool to get urls", url="The url to read the web page of")
def read_web_page(url: str) -> ToolResponse:
    """
    Reads a web page from a given url
    :param url: Url to search
    :return: The pages contents
    """
    events.tool.emit("Read Web Page", f"Reading the web page of: {url}")
    try:
        r = requests.get(url, headers=HEADERS, timeout=10)
        r.raise_for_status()
    except requests.exceptions.RequestException as e:
        return ToolResponse(message=f"Error, could not open the page: {e}")

    if "html" not in r.headers.get("Content-Type", ""):
        return ToolResponse(message="Error, that link isn't a web page")

    text = trafilatura.extract(r.content)
    if not text:
        return ToolResponse(message="No readable text found on this page")

    print(f"[{len(r.content)} bytes of HTML -> {len(text)} characters of text]\n")
    return ToolResponse(message=text[:MAX_CHARS])
