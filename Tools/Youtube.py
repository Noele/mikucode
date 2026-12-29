from ddgs import DDGS
from ddgs.exceptions import DDGSException
from GUI.Events import events
from urllib.parse import parse_qs, urlparse
from DataTypes.ToolResponse import ToolResponse
from Tools.Registry import tool

def get_youtube_id(url: str) -> str | None:
    """
    Gets the video id from a YouTube link
    :return: The id, or None if it isn't a link to a video
    """
    parts = urlparse(url)
    host = (parts.hostname or "").removeprefix("www.").removeprefix("m.")
    if host == "youtu.be":
        return parts.path.strip("/") or None
    if host == "youtube.com":
        if parts.path == "/watch":
            return parse_qs(parts.query).get("v", [None])[0]
        if parts.path.startswith(("/shorts/", "/live/", "/embed/")):
            return parts.path.split("/")[2] or None
    return None


@tool("Finds YouTube videos by name or topic and returns their links", query="The video, channel or topic to search for")
def youtube_search(query: str) -> ToolResponse:
    """
    LLM TOOL: Searches for YouTube videos
    :param query: What to search for
    :return: Up to 5 videos with their links, or an error message for the LLM
    """
    events.tool.emit("YouTube Search", f"Searching YouTube for: {query}")
    try:
        results = DDGS().videos(f"{query} youtube", region="uk-en", max_results=20)
    except DDGSException as e:
        return ToolResponse(message=f"Search failed: {e}")

    lines = []
    for video in results:
        # only keep links that go to a YouTube video
        if get_youtube_id(video["content"] or "") and len(lines) < 5:
            lines.append(f"{video['title']}\n   {video['content']}\n   by {video['uploader']}, {video['duration']} long, published {video['published']}")

    return ToolResponse(message="\n".join(lines) or "No YouTube videos found")