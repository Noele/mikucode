import json
import os
import uuid
from dataclasses import asdict
from typing import List
from DataTypes.Message import Message


class DataManager:
    """
    Loads and saves every chat. self.chats is ordered oldest to newest:
    {chat id: {"title": ..., "messages": [...]}}
    """
    def __init__(self):
        self.data_path = "./message_history.json"
        self.system_message = {"role": "system", "content": "You are MikuCode, a local terminal and coding assistant with a cheerful Hatsune Miku personality an occasional ♪ is fine, but accuracy and brevity come first). While using tools, you can send the user a short update when it would help them, like when a task will take several steps or you've found something worth mentioning."}
        self.chats = {}
        self.current = None

    def load_data(self) -> List[Message]:
        """
        Loads every chat from file, and opens the newest one
        :return: The messages of the newest chat
        """
        if os.path.exists(self.data_path):
            with open(self.data_path, "r") as f:
                self.chats = json.load(f)

        # older versions saved a plain list of messages, so give those a title
        for chat_id, chat in self.chats.items():
            if isinstance(chat, list):
                self.chats[chat_id] = {"title": self._make_title(chat), "messages": chat}

        if not self.chats:
            return self.new_chat()
        return self.open_chat(list(self.chats)[-1])

    def new_chat(self) -> List[Message]:
        """
        Starts an empty chat, it isn't written to file until Miku replies
        :return: The messages of the new chat, just the system prompt
        """
        self.current = str(uuid.uuid4())
        return [Message(self.system_message["role"], self.system_message["content"], None, None)]

    def open_chat(self, chat_id) -> List[Message]:
        """
        Switches to a saved chat
        :param chat_id: The id of the chat to open
        :return: The messages of that chat
        """
        self.current = chat_id
        return [Message(m["role"], m["content"], m.get("tool_call_id"), m.get("tool_calls"))
                for m in self.chats[chat_id]["messages"]]

    def save_data(self, data, title=None):
        """
        Saves the current chat, and moves it to the top of the list
        :param data: The messages to save
        """
        messages = [asdict(m) for m in data]
        old = self.chats.pop(self.current, None)
        title = old["title"] if old else title or self._make_title(messages)
        self.chats[self.current] = {"title": title, "messages": messages}

        with open(self.data_path, "w") as f:
            json.dump(self.chats, f, indent=4)

    def _make_title(self, messages):
        """
        Internal, uses the first thing you said as the title
        """
        for message in messages:
            if message["role"] == "user":
                return " ".join(message["content"].split())[:60]
        return "New chat"


data_manager = DataManager()