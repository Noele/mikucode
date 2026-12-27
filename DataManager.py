import json
import os
import uuid
import tomllib
import sys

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
        self.memory_path = "./memory.yml"
        self.memory: List[str] = self.load_llm_memory()
        self._system_message = "You are MikuCode, a local terminal and coding assistant with a cheerful Hatsune Miku personality (an occasional ♪ is fine, but accuracy and brevity come first). While using tools, you can send the user a short update when it would help them, like when a task will take several steps or you've found something worth mentioning."
        self.chats = {}
        self.current = None

        self.SERVER_PORT = None
        self.SERVER_URL = None
        self.SERVER_PATH = None
        self.CONTEXT_SIZE = None
        self.MODEL_PATH = None
        self.DEVICE = None
        self.FLAGS = None
        self.SERVER_ENV = None
        self.load_config()

    def get_system_message(self) -> dict[str, str]:
        """
        Creates and returns the system message appended with the LLM's memory
        :return dict[str, str]: The system message
        """
        message = self._system_message
        if self.memory:
            message += "\n\nYou currently remember the following:\n" + "\n".join(f"{i+1}. {v}" for i, v in enumerate(self.memory))
        return {"role": "system", "content": message}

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
        system_message = self.get_system_message()
        return [Message(system_message["role"], system_message["content"], None, None)]

    def open_chat(self, chat_id) -> List[Message]:
        """
        Switches to a saved chat
        :param chat_id: The id of the chat to open
        :return: The messages of that chat
        """
        self.current = chat_id
        return [Message(m["role"], m["content"], m.get("tool_call_id"), m.get("tool_calls"),
                        m.get("hidden", False))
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

    def _save_llm_memory(self, memory:List[str]) -> None:
        """
        Saves the llms memory
        :param memory: The list of items to save
        :return: None
        """
        with open(self.memory_path, "w") as f:
            f.write("\n".join(memory))

    def load_llm_memory(self) -> List[str]:
        """
        Loads the llms memory
        :return List[str]: The loaded memory
        """
        memory = []
        if os.path.exists(self.memory_path):
            with open(self.memory_path, "r") as f:
                memory = [line.strip() for line in f if line.strip()]

        return memory

    def add_item_to_llm_memory(self, item:str) -> None:
        """
        Adds an item to the llms memory
        :param item: The item to remember
        :return: None
        """
        item = " ".join(item.split())
        self.memory.append(item)
        self._save_llm_memory(self.memory)

    def remove_item_from_llm_memory(self, index:int) -> str:
        """
        Removes an item from the llms memory
        :param index: Index of the item to forget
        :return: The item that was removed
        """
        forgotten_item = self.memory.pop(index-1)
        self._save_llm_memory(self.memory)
        return forgotten_item

    def load_config(self):
        """
        Loads config.toml, checks every required setting is present and valid, and stores them on the class.
        Exits with a message if anything is missing or wrong
        :return: None
        """
        if not os.path.exists("config.toml"):
            print("config.toml does not exist, exiting.")
            sys.exit()

        with open("config.toml", "rb") as f:
            settings = tomllib.load(f)

        if "server" not in settings or "llm" not in settings:
            print("config.toml is malformed, ensure it contains all the required fields, exiting.")
            sys.exit()

        server = settings["server"]
        llm = settings["llm"]

        if "server_port" not in server or "path" not in server or "context_size" not in llm or "model_path" not in llm or "device" not in llm or "flags" not in llm:
            print("config.toml is malformed, ensure it contains all the required fields, exiting.")
            sys.exit()

        if server["server_port"] == "":
            print("server_port in config.toml is empty. exiting.")
            sys.exit()

        if not str(server["server_port"]).isnumeric():
            print("server_port in config.toml must be numerical, exiting.")
            sys.exit()

        if not os.path.isfile(server["path"]):
            print(f"The llama-server at {server['path']} does not exist, check path in config.toml, exiting.")
            sys.exit()

        if not isinstance(llm["context_size"], int) or llm["context_size"] <= 0:
            print("context_size in config.toml must be a whole number above 0, exiting.")
            sys.exit()

        if not os.path.isfile(llm["model_path"]):
            print(f"The model at {llm['model_path']} does not exist, check model_path in config.toml, exiting.")
            sys.exit()

        if not isinstance(llm["device"], str) or llm["device"] == "":
            print("device in config.toml is empty, exiting.")
            sys.exit()

        if not isinstance(llm["flags"], list) or not all(isinstance(flag, str) for flag in llm["flags"]):
            print("flags in config.toml must be a list of strings, e.g. [\"-fa\", \"on\"], exiting.")
            sys.exit()

        # [server.env] is optional, and so are set and unset inside it
        env = server.get("env", {})
        if not isinstance(env, dict):
            print("[server.env] in config.toml must be a section, exiting.")
            sys.exit()

        env_set = env.get("set", {})
        if not isinstance(env_set, dict) or not all(isinstance(value, str) for value in env_set.values()):
            print("set in [server.env] must be a table of strings, e.g. set = { CUDA_VISIBLE_DEVICES = \"0\" }, exiting.")
            sys.exit()

        env_unset = env.get("unset", [])
        if not isinstance(env_unset, list) or not all(isinstance(name, str) for name in env_unset):
            print("unset in [server.env] must be a list of strings, e.g. unset = [\"VK_LOADER_DRIVERS_SELECT\"], exiting.")
            sys.exit()

        self.SERVER_PORT = str(server["server_port"])
        self.SERVER_URL = f"http://localhost:{self.SERVER_PORT}/v1/chat/completions"
        self.SERVER_PATH = server["path"]
        self.CONTEXT_SIZE = llm["context_size"]
        self.MODEL_PATH = llm["model_path"]
        self.DEVICE = llm["device"]
        self.FLAGS = llm["flags"]

        # the environment llama-server is started with: a copy of the current one, with [server.env] unset
        # removed, then set added. Unset runs first, so a variable in both ends up set. os.environ itself is
        # left alone, so the rest of MikuCode isn't affected
        server_env = os.environ.copy()
        for name in env_unset:
            server_env.pop(name, None)
        server_env.update(env_set)
        self.SERVER_ENV = server_env


data_manager = DataManager()