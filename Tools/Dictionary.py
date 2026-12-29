import requests
from GUI.Events import events
from DataTypes.ToolResponse import ToolResponse
from Tools.Registry import tool
from Helpers.Web import make_web_request

@tool("Looks up what an English word means, with examples. Use when the user asks what a word means", word="The word to get the meaning of, example \"Code\"")
def get_dictionary_meaning(word: str) -> ToolResponse:
    """
    Gets definitions of a word
    :param word: The word to get a definition of
    :return str: The definition of the word
    """
    if not isinstance(word, str) or not word.strip():
        return ToolResponse(message="You must supply a word to use this tool.")

    events.tool.emit("Get Dictionary Meaning", f"Getting the meaning of {word}")

    r = make_web_request(f"https://api.dictionaryapi.dev/api/v2/entries/en/{requests.utils.quote(word)}", timeout=15, api_name="Dictionary API",
                         status_messages={404: f"The dictionary has no entry for {word}, it may be misspelt or not a real word"})

    if not r.OK:
        return ToolResponse(message=r.content)

    data = r.data

    if not isinstance(data, list):
        return ToolResponse(message="The dictionary website returned malformed JSON data")

    if len(data) == 0:
        return ToolResponse(message=f"The dictionary website returned no results for {word}")

    output = f""
    for entry in data:
        if not isinstance(entry, dict):
            return ToolResponse(message="The dictionary website returned malformed JSON data")

        if not "word" in entry or not "meanings" in entry:
             return ToolResponse(message="The dictionary website returned malformed JSON data")

        word = entry["word"]

        if len(entry["meanings"]) == 0:
            return ToolResponse(message="The dictionary website returned malformed JSON data")

        meanings = entry["meanings"]

        for wordclass in meanings:
            if not "partOfSpeech" in wordclass or not "definitions" in wordclass or len(wordclass["definitions"]) == 0:
                continue

            definitions = wordclass["definitions"]

            output += f"\n{wordclass["partOfSpeech"]}\n"
            for i, definition in enumerate(definitions):
                if i >= 3:
                    break
                if "definition" in definition:
                    output += f"Definition {i + 1}: {definition["definition"]}\n"
                    if "example" in definition and len(definition["example"]) > 0:
                        output += f" Example: {definition["example"]}\n"

    if output == "":
        return ToolResponse(message=f"No definitions found for {word}")

    return ToolResponse(message=f"{word}\n{output}")