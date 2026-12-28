BLOCKED = {".ssh", ".gnupg", ".mozilla", ".librewolf", ".thunderbird", ".password-store", ".aws", ".git-credentials"}

TEXT_FILE_EXTENSIONS = [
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