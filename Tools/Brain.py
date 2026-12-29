from DataManager import data_manager
from DataTypes.ToolResponse import ToolResponse
from GUI.Events import events
from Tools.Registry import tool

@tool(
    "Save a lasting fact about the user so you remember it in future chats. "
    "Call this straight away, without being asked, whenever the user tells you something about "
    "themselves that will still be true later: their name, pronouns, hobbies, projects, pets, "
    "preferences, setup (e.g. 'I use Arch', 'my GPU is a 3060'), or how they want you to reply. "
    "Do not save passing moods, one-off tasks, or things you already remember.",
    item="One short fact in third person, e.g. 'Plays WoW as a shaman' or 'Prefers short answers'"
)
def remember(item:str) -> ToolResponse:
    """
    Allows the LLM to remember things
    :param item: The item to remember
    :return:
    """
    if not isinstance(item, str) or not item.strip():
        return ToolResponse(message="Cannot remember a blank item")

    events.tool.emit("Remember", f"Remembering: {item}")
    data_manager.add_item_to_llm_memory(item)
    return ToolResponse(message=f"\"{item}\" has been added to memory")

@tool("Forget an item from memory using its index", index="The index of the item to forget")
def forget(index:str) -> ToolResponse:
    """
    Forget an item from memory using its index
    :param index: Index of the memory to forget
    :return: Success/Fail message
    """
    index = index.strip()

    if not index.isnumeric() or not isinstance(index, str):
        return ToolResponse(message=f"{index} is not a whole number")

    index = int(index)
    if index < 1:
        return ToolResponse(message="Index cannot be below 1, Memories start at 1")

    if index > len(data_manager.memory):
        return ToolResponse(message="Index is out of bounds")

    removed_item = data_manager.remove_item_from_llm_memory(index)

    events.tool.emit("Forget", f"Forgetting: {removed_item}")

    return ToolResponse(message=f"{removed_item} was removed from memory, if this was a mistake, call remember on it to undo")