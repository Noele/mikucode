from dataclasses import dataclass
from typing import List


@dataclass
class Function:
    name:str
    arguments: str

@dataclass
class ToolCall:
    id: str
    type: str
    function: Function

@dataclass
class Message:
    role:str
    content:str
    tool_call_id: str
    tool_calls: List[ToolCall]
    hidden: bool = False  # kept for the llm, but not shown in the chat window