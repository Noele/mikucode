import datetime
import webbrowser
from DataTypes.ToolResponse import ToolResponse
from Tools.Registry import tool

from GUI.Events import events

@tool("Opens a URL in the user's browser so they can see it. It can't read the page, use read_web_page for that. Only use it when the user asks you to open or find something to look at. Accepts http and https links only.", url="The full URL to open, starting with http:// or https://")
def open_url(url:str) -> ToolResponse:
    """
    Opens a url in the users browser
    :param url: Url to open
    :return: Whether we successfully opened a url or not
    """
    events.tool.emit("Open URL", f"Opening {url}")
    if not isinstance(url, str) or not url.strip():
        return ToolResponse(message="Cannot open a blank url")
    if not url.startswith(("http://", "https://")):
        return ToolResponse(message="Can only open web links that start with http:// or https://")
    successful_open = webbrowser.open(url)
    if not successful_open:
        return ToolResponse(message="The webpage did not open correctly")
    return ToolResponse(message=f"Opened {url} in the users browser")

@tool("Gets the current date and time")
def get_date_time()-> ToolResponse:
    """
    Gets the current time and date
    :return: The current time and date
    """
    return ToolResponse(message=str(datetime.datetime.now().strftime("%A %d %B %Y, %H:%M")))
