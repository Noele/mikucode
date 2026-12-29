import send2trash
import sys
from GUI.Events import events
from DataTypes.ToolResponse import ToolResponse
from Tools.Registry import tool
from Helpers.FileConstants import BLOCKED
from pathlib import Path

@tool("Sends a file or directory to the trash bin in a recoverable way", path="The full absolute path of the file or directory to send to the trash", approval_required=True, prompt_always_allow=False)
def delete_file(path: str) -> ToolResponse:
    """
    Sends a file or directory to the system trash. Only paths inside the home folder or on
    other drives are allowed, never the home folder itself, protected folders like .ssh, or symlinks
    :param path: The absolute path of the file or directory to delete
    :return: A message for Miku saying it was sent to the trash, or why it wasn't
    """
    events.tool.emit("Delete File", f"Sending {path} to the trash bin")

    if not isinstance(path, str):
        return ToolResponse(message="Path must be a string")

    if path == "":
        return ToolResponse(message="Path cannot be empty")

    if not Path(path).expanduser().is_absolute():
        return ToolResponse(message="Use the full absolute path, for example /home/user/location/file.txt")

    file = Path(path).expanduser().resolve()

    if not file.exists():
        return ToolResponse(message="The provided file or directory does not exist")

    home = Path.home()

    if sys.platform == "win32":
        if {name.lower() for name in BLOCKED} & {part.lower() for part in file.parts}:
            return ToolResponse(message="File restricted.")

        in_home = str(home).lower() in {str(parent).lower() for parent in file.parents}
        on_other_drive = not str(file).lower().startswith("c:") and file.parent != file
        if not (in_home or on_other_drive):
            return ToolResponse(message="Only files inside the home folder or other drives can be deleted, and not the home folder itself")
    else:
        if BLOCKED & set(file.parts):
            return ToolResponse(message="File restricted.")

        in_home = home in file.parents
        on_other_drive = str(file).startswith(("/mnt/", "/run/media/"))
        if not (in_home or on_other_drive) or file.is_mount():
            return ToolResponse(message="Only files inside the home folder or inside other drives can be deleted, and not the home folder itself, nor the drives themselves")

    if Path(path).expanduser().absolute() != file:
        return ToolResponse(message="Symlinked files are not supported for deletion, use absolute paths")

    try:
        send2trash.send2trash(str(file))
    except (send2trash.exceptions.TrashPermissionError, PermissionError):
        return ToolResponse(message="You do not have permission to delete this file or folder")

    return ToolResponse(message="The file has been sent to the users trash bin, the file can be recovered by the user")
