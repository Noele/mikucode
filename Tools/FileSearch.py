from GUI.Events import events
from Tools.Registry import tool
import os
from pathlib import Path


text_file_extensions = [
    ".txt", ".text", ".log", ".asc", ".nfo",
    ".readme",

    ".md", ".markdown", ".rst", ".adoc",
    ".asciidoc", ".wiki", ".org", ".pod",

    ".csv", ".tsv", ".json", ".jsonl",
    ".xml", ".yaml", ".yml", ".toml",
    ".ini", ".conf", ".properties",

    ".py", ".js", ".ts", ".java", ".c", ".h",
    ".cpp", ".cs", ".php", ".rb", ".go", ".rs",
    ".swift", ".kt", ".sh", ".bash", ".bat",
    ".ps1", ".pl", ".r", ".lua", ".sql",

    ".html", ".htm", ".css", ".scss", ".sass",
    ".less", ".svg", ".webmanifest",

    ".eml", ".ics", ".vcf",

    ".diff", ".patch", ".gitignore",
    ".gitattributes", ".editorconfig",
    ".dockerfile", ".makefile", ".gradle",
    ".cmake"
]
SKIP_LIST = [".venv", ".git", "node_modules", "__pycache__"]
home = Path.home()

MAX_ENTRIES = 200
MAX_CHARS = 4000

MAX_LINE_COUNT = 10000
MAX_MATCH_COUNT = 50

BLOCKED = {".ssh", ".gnupg", ".mozilla", ".librewolf", ".thunderbird", ".password-store", ".aws", ".git-credentials"}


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

@tool("Read the contents of a text based file (.txt, .py, .xml, .json, ect)", path="The path of the file", start_index="The start index of where to read from, a numerical digit such as \"5\", \"0\" to read from the start ")
def read_file(path: str, start_index:str) -> str:
    """
    Reads a file
    :param path: full path of the file to read
    :param start_index: The start index of where to read from, a numerical digit such as "5", "0" to read from the start
    :return: Contents of the file
    """
    if not start_index.isnumeric():
        return "start_index must be numeric"

    start_index = int(start_index)
    file = Path(path).expanduser().resolve()
    if BLOCKED & set(file.parts):
        return "File restricted."
    if not file.is_file():
        return "File does not exist."
    with open(file, "r", errors="replace") as f:
        data = f.read()
        if len(data) <= MAX_CHARS:
            return data

        return f"File too large, showing data from {start_index} to {start_index + MAX_CHARS} of {len(data)}\n{data[start_index:start_index + MAX_CHARS]}"

@tool("Searches the text files in a folder for a string, and returns each matching file with the line number and text", path="The path to search", query="The string to find in files, plain text, not a pattern")
def search_in_files(path, query:str) -> str:
    """
    Searches text files in a folder for a string, skipping blocked and noisy folders
    :param path: The folder to search
    :param query: The plain text to look for
    :return: Each match with its file, line number and start_index, or a message if nothing was found
    """
    folder = Path(path).expanduser().resolve()  # turns "~/.ssh" or "../.ssh" into the full real path
    if BLOCKED & set(folder.parts):
        return f"{path} is not allowed"

    if not os.path.isdir(folder):
        return f"{path} is not a directory"

    match_count = 0
    matches = []
    trim_count = 100

    for (parent, folders, files) in os.walk(folder):
        for sub_folder in folders.copy():
            if sub_folder in SKIP_LIST or sub_folder in BLOCKED:
                folders.remove(sub_folder)

        if match_count >= MAX_MATCH_COUNT:
            break
        for file in files:
            if match_count >= MAX_MATCH_COUNT:
                break
            if not any(file.lower().endswith(ext) for ext in text_file_extensions):
                continue
            if not os.path.isfile(os.path.join(parent, file)):
                continue   # broken shortcut (symlink), nothing to open
            try:
                with open(os.path.join(parent, file), "r", errors="replace") as f:
                    character_count = 0
                    for i, line in enumerate(f, start=1):
                        if query.lower() in line.lower():
                            line = line.strip()
                            if len(line) > trim_count:
                                line = line[:trim_count] + "... (Line too long, trimmed)"

                            matches.append(f"Match in ({os.path.join(parent, file)}) on line {i}, starts at character {character_count}, pass this as start_index to read_file: {line}")
                            match_count += 1
                            break
                        if i > MAX_LINE_COUNT:
                            break
                        character_count += len(line)

            except PermissionError:
                continue

    if not matches:
        return f"No matches for {query}"

    out = ""
    if match_count >= MAX_MATCH_COUNT:
        out = f"Showing the first {MAX_MATCH_COUNT} matches, there may be more, try a narrower folder or query:\n"

    return out + "\n".join(matches)