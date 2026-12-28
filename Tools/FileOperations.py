import send2trash
from GUI.Events import events
from Tools.Registry import tool
from Helpers.FileConstants import BLOCKED
from pathlib import Path

@tool("Sends a file or directory to the trash bin in a recoverable way", path="The full absolute path of the file or directory to send to the trash", approval_required=True, prompt_always_allow=False)
def delete_file(path: str) -> str:
    events.tool.emit("Delete File", f"Sending {path} to the trash bin")

    if not isinstance(path, str):
        return "Path must be a string"

    if path == "":
        return "Path cannot be empty"

    file = Path(path).expanduser().resolve()
    if not file.exists():
        return "The provided file or directory does not exist"

    if BLOCKED & set(file.parts):
        return "File restricted."

    home = Path.home()
    if file == home or home not in file.parents:
        return "Only files inside the home folder can be deleted, not the home folder itself"

    if Path(path).expanduser().absolute() != file:
        return "Symlinked files are not supported for deletion, use absolute paths"

    try:
        send2trash.send2trash(str(file))
    except send2trash.exceptions.TrashPermissionError:
        return "You do not have permission to delete this file or folder"

    return "The file has been sent to the users trash bin, the file can be recovered by the user"
