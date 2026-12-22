from DataManager import data_manager
from GUI.Events import events
from Tools.Registry import tool

@tool("Remember an item about the user, such as their name", item="The item to remember")
def remember(item:str) -> str:
    """
    Allows the LLM to remember things
    :param item: The item to remember
    :return:
    """
    if not isinstance(item, str) or not item.strip():
        return "Cannot remember a blank item"

    events.tool.emit("Remember", f"Remembering: {item}")
    data_manager.add_item_to_llm_memory(item)
    return f"\"{item}\" has been added to memory"
