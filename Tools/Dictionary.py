import requests
from GUI.Events import events
from Tools.Registry import tool

@tool("Looks up what an English word means, with examples. Use when the user asks what a word means", word= "The word to get the meaning of, example \"Code\"")
def get_dictionary_meaning(word: str) -> str:
    """
    Gets definitions of a word
    :param word: The word to get a definition of
    :return str: The definition of the word
    """
    if not isinstance(word, str) or not word.strip():
        return "You must supply a word to use this tool."

    events.tool.emit("Get Dictionary Meaning", f"Getting the meaning of {word}")
    try:
        r = requests.get(f"https://api.dictionaryapi.dev/api/v2/entries/en/{requests.utils.quote(word)}", timeout=15)
    except requests.exceptions.Timeout:
        return "Dictionary website timed out trying to access dictionary data"
    except requests.exceptions.ConnectionError:
        return "Could not connect to the dictionary website, inform the user that their internet is likely down"

    if r.status_code == 404:
        return f"The dictionary has no entry for {word}, it may be misspelt or not a real word"
    if r.status_code != 200:
        return "The status code of the request was not 200, inform the user that the dictionary website may be down, or their internet may be having issues"

    try:
        data = r.json()
    except requests.exceptions.JSONDecodeError:
        return "The dictionary website returned invalid JSON data"

    if not isinstance(data, list):
        return "The dictionary website returned malformed JSON data"

    if  len(data) == 0:
        return f"The dictionary website returned no results for {word}"

    output = f""
    for entry in data:
        if not isinstance(entry, dict):
            return "The dictionary website returned malformed JSON data"

        if not "word" in entry or not "meanings" in entry:
             return "The dictionary website returned malformed JSON data"

        word = entry["word"]

        if len(entry["meanings"]) == 0:
            return "The dictionary website returned malformed JSON data"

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
        return f"No definitions found for {word}"

    return f"{word}\n{output}"