
class ToolResponse:
    def __init__(self, message, files: list[str] | None = None) -> None:
        self.message = message
        self.files = files or []
