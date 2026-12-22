import os
from pathlib import Path
home = Path.home()
from GUI.Events import events
MAX_ENTRIES = 200
MAX_CHARS = 4000
from Tools.Registry import tool

@tool("Lists the files on the users system from a given path", path="The path of the directory to list")
def list_directory(path:str) -> str:
    """
    LLM TOOL: Lists the files and folders in a directory
    :param path: The directory to list
    :return: One name per line, folders end with /, or an error message for the LLM
    """
    events.tool.emit("List Directory", f"Listing directory {path}")
    path = os.path.expanduser(path)

    try:
        names = sorted(os.listdir(path))
    except OSError as e:
        return f"Error, could not list {path}: {e.strerror}"

    if not names:
        return f"{path} is empty"

    lines = [name + "/" if os.path.isdir(os.path.join(path, name)) else name for name in names[:MAX_ENTRIES]]
    if len(names) > MAX_ENTRIES:
        lines.append(f"... and {len(names) - MAX_ENTRIES} more")

    return "\n".join(lines)

@tool("Gets the home directory of the users computer")
def get_home_directory() -> str:
    """
    :return: The home directory of the users computer
    """
    return str(home)


BLOCKED = {".ssh", ".gnupg", ".mozilla", ".librewolf", ".thunderbird", ".password-store", ".aws", ".git-credentials"}

@tool("Read the contents of a text based file (.txt, .py, .xml, .json, ect)", path="The path of the file")
def read_file(path: str) -> str:
    """
    Reads a file
    :param path: full path of the file to read
    :return: Contents of the file
    """
    events.tool.emit("Read File", f"reading file {path}")
    file = Path(path).expanduser().resolve()
    if BLOCKED & set(file.parts):
        return "File restricted."
    if not file.is_file():
        return "File does not exist."
    with open(file, "r", errors="replace") as f:
        return f.read(MAX_CHARS)
