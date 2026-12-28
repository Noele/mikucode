from typing import Callable

TOOLS = {}

def tool(description, approval_required=False, prompt_always_allow=True, **parameter_help):
    """
    Registers a function as a tool Miku can call
    :param description: What the tool does, shown to Miku
    :param approval_required: If True, the user is asked to Allow or Deny each time Miku tries to use it
    :param prompt_always_allow: If False, the approval card has no "Always allow" button, so the user is asked
                                every time. For risky tools, like deleting files
    :param parameter_help: A description for each of the function's parameters, by name
    :return: The decorator, which registers the function and returns it unchanged
    """
    def register(function):
        TOOLS[function.__name__] = {
            "function": function,
            "description": description,
            "parameters": parameter_help,
            "approval_required": approval_required,
            "prompt_always_allow": prompt_always_allow,
        }
        return function
    return register


def create_tool_definitions():
    """
    Converts the list of tools into the format Llama.cpp takes
    :return: The dict of tools
    """
    tool_definitions = []
    for name, info in TOOLS.items():

        definition = {
            "type": "function",
            "function": {
            "name": name,
            "description": info["description"],
            "parameters": {}
        }}

        definition["function"]["parameters"] = {
            "type": "object",
            "properties": {},
            "required": []
        }

        for parameter, description in info["parameters"].items():
            definition["function"]["parameters"]["properties"][parameter] = {"type": "string", "description": description}
            definition["function"]["parameters"]["required"].append(parameter)
        tool_definitions.append(definition)
    return tool_definitions

def needs_approval(tool_name:str) -> bool:
    """
    Checks whether a tool has to be approved by the user before it runs
    :param tool_name: The name of the tool
    :return: True if it needs approval, False if not, or if there's no tool by that name
    """
    entry = TOOLS.get(tool_name)
    if entry is None:
        return False
    return entry["approval_required"]


def can_always_allow(tool_name:str) -> bool:
    """
    Checks whether the user may choose "Always allow" for a tool
    :param tool_name: The name of the tool
    :return: True if "Always allow" can be offered, False if the tool must be approved every time,
             or if there's no tool by that name
    """
    entry = TOOLS.get(tool_name)
    if entry is None:
        return False
    return entry["prompt_always_allow"]


def format_arguments(args: dict) -> str:
    """
    Formats a tool call's arguments for the approval card, one "name: value" line per argument
    :param args: The arguments Miku passed to the tool, by parameter name
    :return: The text to show on the card
    """
    return "\n".join(f"{name}: {value}" for name, value in args.items())


def get_tool_from_name(tool_name:str) -> Callable | None:
    entry = TOOLS.get(tool_name)
    if entry is None:
        return None
    return entry["function"]
