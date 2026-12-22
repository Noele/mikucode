import json
from typing import Callable, Any
from Tools.WikipediaSearch import wikipedia_search

from Tools.FileSearch import list_directory, get_home_directory, read_file
from Tools.WebSearch import web_search, read_web_page
from Tools.General import get_date_time, open_url
from Tools.Youtube import youtube_search
from Tools.Math import calculate
from Tools.Weather import get_weather, get_long_lat
from Tools.Dictionary import get_dictionary_meaning
from Tools.Brain import remember

from DataTypes.LLMResponse import LLMResponse
from DataTypes.Message import Message, ToolCall, Function
from DataManager import data_manager

import requests
import subprocess
import atexit
import uuid
from GUI.Events import events
from dataclasses import asdict

import ctypes
import signal

def die_with_parent():
    """
    Linux only: stops the server if MikuCode dies, even if it's force killed
    """
    PR_SET_PDEATHSIG = 1
    ctypes.CDLL("libc.so.6").prctl(PR_SET_PDEATHSIG, signal.SIGTERM)

class LLM:
    CONTEXT_SIZE = 16384
    COMPACT_AT = 0.7  # Summarise when 70% full
    KEEP_TURNS = 3 # How many messages to leave intact
    KEEP_TOOL_RESULTS = 3 # Same as turns, but for tools

    """
    Main LLM class, handles sending and receiving messages, tool calls
    """
    def __init__(self):
        self.message_history = data_manager.load_data()
        self.tools = [{
            "type": "function",
            "function": {
                "name": "wikipedia_search",
                "description": "Search wikipedia for a specific prompt",
                "parameters": {
                    "type": "object",
                    "properties": {"query": {"type": "string", "description": "Search query"}},
                    "required": ["query"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "web_search",
                "description": "Search the web for a specific query, use read_web_page to visit urls if required",
                "parameters": {
                    "type": "object",
                    "properties": {"query": {"type": "string", "description": "Search query"}},
                    "required": ["query"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "open_url",
                "description": "Opens a url in the users browser, only accepts https and http links. Only use this when the user asks you to open something",
                "parameters": {
                    "type": "object",
                    "properties": {"url": {"type": "string", "description": "The url to open"}},
                    "required": ["url"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "remember",
                "description": "Remember an item about the user, such as their name",
                "parameters": {
                    "type": "object",
                    "properties": {"item": {"type": "string", "description": "The item to remember"}},
                    "required": ["item"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_dictionary_meaning",
                "description": "Looks up what an English word means, with examples. Use when the user asks what a word means",
                "parameters": {
                    "type": "object",
                    "properties": {"word": {"type": "string", "description": "The word to get the meaning of, example \"Code\""}},
                    "required": ["word"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_long_lat",
                "description": "Gets the Longitude and Latitude of places that match the search query, used mainly for the get_weather tool",
                "parameters": {
                    "type": "object",
                    "properties": {"place_name": {"type": "string", "description": "The town or village on its own, without the county or country, e.g. St Andrews"}},
                    "required": ["place_name"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_weather",
                "description": "Gets the weather from a particular Longitude and Latitude, use the get_long_lat tool for this",
                "parameters": {
                    "type": "object",
                    "properties": {"long": {"type": "string", "description": "The Longitude of the place to get the weather of, example \"115.8614\""},
                                   "lat": {"type": "string", "description": "The Latitude of the place to get the weather of, example \"-31.95224\""}},
                    "required": ["long", "lat"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "read_web_page",
                "description": "Reads a web page from a url, use web_search tool to get urls",
                "parameters": {
                    "type": "object",
                    "properties": {"url": {"type": "string", "description": "The url to read the web page of"}},
                    "required": ["url"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "list_directory",
                "description": "Lists the files on the users system from a given path",
                "parameters": {
                    "type": "object",
                    "properties": {"path": {"type": "string", "description": "The path of the directory to list"}},
                    "required": ["path"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "calculate",
                "description": "Works out a maths expression. Always use this instead of doing maths yourself, and pass the whole expression in one go. Supports + - * / // % ** and every function in Python's math module, plus abs, round, min, max, sum, mean, median and stdev, e.g. mean([1, 2, 3]). Angles are in radians, so use sin(radians(30)) for degrees",
                "parameters": {
                    "type": "object",
                    "properties": {"expression": {"type": "string", "description": "The full expression, e.g. (12.5 * 3) + sqrt(2)"}},
                    "required": ["expression"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_home_directory",
                "description": "Gets the home directory of the users computer",
                "parameters": {
                    "type": "object",
                    "properties": {}
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "youtube_search",
                "description": "Finds YouTube videos by name or topic and returns their links.",
                "parameters": {
                    "type": "object",
                    "properties": {"query": {"type": "string", "description": "The video, channel or topic to search for"}},
                    "required": ["query"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "read_file",
                "description": "Read the contents of a text based file (.txt, .py, .xml, .json, ect)",
                "parameters": {
                    "type": "object",
                    "properties": {"path": {"type": "string", "description": "The path of the file"}},
                    "required": ["path"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_date_time",
                "description": "Gets the current date and time",
                "parameters": {
                    "type": "object",
                    "properties": {}
                },
            },
        },
        ]


        self.tool_links:dict[str, Callable[..., Any]] = {"wikipedia_search": wikipedia_search, "web_search":web_search, "read_web_page": read_web_page, "youtube_search": youtube_search,
                                                         "get_date_time": get_date_time, "open_url": open_url,
                                                         "calculate": calculate,
                                                         "get_weather": get_weather, "get_long_lat": get_long_lat,
                                                         "get_dictionary_meaning": get_dictionary_meaning,
                                                         "remember": remember,
                                                         "list_directory": list_directory, "get_home_directory": get_home_directory, "read_file": read_file}

        self.process = subprocess.Popen(
            ["./llama.cpp/build/bin/llama-server", "-m", "./models/Qwen3.5-9B-Q4_K_M.gguf", "--port", "8080", "-c", str(self.CONTEXT_SIZE)],
            # stdout=subprocess.DEVNULL,
            # stderr=subprocess.DEVNULL
            stdout=None,
            stderr=None,
            preexec_fn=die_with_parent,
        )

        atexit.register(self.cleanup)
        self.stop_requested = False

    def _summarise_tool_results(self, keep=3):
        """
        Replaces old tool results with short summaries to free up context
        :param keep: How many of the newest results to leave alone
        """
        question = [m.content for m in self.message_history if m.role == "user"][-1]
        tool_messages = [m for m in self.message_history if m.role == "tool"]

        for message in tool_messages[:-keep]:
            # skip ones that are already short, or already summarised
            if len(message.content) < 600 or message.content.startswith("[Summary]"):
                continue

            events.status.emit("Miku is summarising old tool results...")
            try:
                resp = requests.post(
                    "http://localhost:8080/v1/chat/completions",
                    json={
                        "messages": [{"role": "user",
                                      "content": f"Summarise this tool result in under 80 words. Keep names, numbers, links, file paths and anything useful for this request: {question}\n\nTool result:\n{message.content}"}],
                        "chat_template_kwargs": {"enable_thinking": False},
                        "max_tokens": 200,
                    },
                    timeout=60,
                )
                resp.raise_for_status()
                summary = resp.json()["choices"][0]["message"]["content"]
            except Exception as e:
                print(f"Could not summarise a tool result: {e}")
                summary = message.content[:300] + "... (cut short)"

            message.content = f"[Summary] {summary}"

    def _compact_history(self):
        """
        Replaces older messages with a summary, stored in the system prompt
        """
        user_indexes = [i for i, m in enumerate(self.message_history) if m.role == "user"]
        if len(user_indexes) <= self.KEEP_TURNS:
            return

        cut = user_indexes[-self.KEEP_TURNS]
        prompt = data_manager.get_system_message()["content"]
        old_summary = self.message_history[0].content.partition("Summary of the conversation so far:\n")[2]
        transcript = "\n".join(f"{m.role}: {m.content}" for m in self.message_history[1:cut] if m.content)

        events.status.emit("Miku is summarising the chat...")
        try:
            resp = requests.post(
                "http://localhost:8080/v1/chat/completions",
                json={
                    "messages": [{"role": "user",
                                  "content": "Summarise this conversation in under 300 words. Keep names, file paths, decisions and anything unfinished.\n" + old_summary + "\n\n" + transcript}],
                    "chat_template_kwargs": {"enable_thinking": False},
                },
                timeout=120,
            )
            resp.raise_for_status()
            summary = resp.json()["choices"][0]["message"]["content"]
        except Exception as e:
            print(f"Could not summarise the chat: {e}")
            return

        if summary:
            system = Message("system", f"{prompt}\n\nSummary of the conversation so far:\n{summary}", None, None)
            self.message_history = [system] + self.message_history[cut:]

    def _build_message_history(self):
        """
        Builds the message history from the "Message" list, formatted correctly for the HTTP request
        Null fields are not appended
        :return: List of message dicts, with empty fields left out
        """
        internal_message_history = []
        for message in self.message_history:
            fields = asdict(message)
            internal_message_history.append({k: v for k, v in fields.items() if v is not None})
        return internal_message_history

    def cleanup(self):
        """
        Terminates the LLM process and then waits for it to cleanly shutdown
        :return:
        """
        self.process.terminate()
        self.process.wait()

    def append_message_to_history(self, role, message, tool_call_id=None, tool_calls=None) -> None:
        """
        Appends a message to the message history, does not prompt the llm to respond
        :param role: The role of the entity (asssistant/tool/user)
        :param message: The message content to be appended
        :param tool_call_id: Optionally a tool call id for cross-referencing tool responses
        :param tool_calls: Optionally which tools has been invoked during the message
        :return:
        """
        self.message_history.append(Message(role, message, tool_call_id, tool_calls))

    def send_and_receive_llm_message(self, role=None, message=None) -> LLMResponse | None:
        """
        Prompts the LLM to generate a response, also optionally appends a new message to the history
        :param role: The user that is sending a message, usually tool/user
        :param message: The message to be appended to the history
        :return: Either a response message from the LLM, or None
        """
        events.status.emit(f"Miku is thinking...")
        if role and message:
            self.append_message_to_history(role, message)

        resp = requests.post(
            "http://localhost:8080/v1/chat/completions",
            json={
                "messages": self._build_message_history(),
                "tools": self.tools,
                "temperature": 0.7,
            },
        )
        if resp.status_code == 200:
            if resp.json()["choices"][0]["message"].get("tool_calls"):
                return self._handle_tool_call(resp)

            response = self._handle_regular_response(resp)
            return response
        else:
            raise Exception(f"Errored with response code {resp.status_code}: {resp.text}")

    def create_title_from_llm_call(self, prompt) -> str | None:
        """
        Creates a short title from the first message of a chat
        :param prompt: The first message the user sent
        :return: The title, or None if it failed
        """
        try:
            response = requests.post(
                "http://localhost:8080/v1/chat/completions",
                json={
                    "messages": [{"role": "user",
                                  "content": f"Write a title of 2 to 5 words for a chat that starts with the message below. Reply with only the title.\n\n{prompt[:1000]}"}],
                    "chat_template_kwargs": {"enable_thinking": False},
                    "temperature": 0.3,
                    "max_tokens": 30,
                },
                timeout=30,
            )
            response.raise_for_status()
            title = response.json()["choices"][0]["message"]["content"]
            return title.strip().strip('"*')[:60] or None
        except Exception as e:
            print(f"Could not create a title: {e}")
            return None

    def _handle_tool_call(self, response):
        """
        Handles an llm tool call
        :param response:
        :return:
        """
        msg = response.json()["choices"][0]["message"]
        if msg.get("content") and msg["content"].strip():
            events.message.emit("Miku", msg["content"])
        calls = []
        responses = []

        if msg.get("tool_calls"):
            for call in msg["tool_calls"]:
                name = call["function"]["name"]
                raw_args = call["function"]["arguments"]
                call_id = str(uuid.uuid4())
                events.status.emit(f"Miku is using {name}...")

                try:
                    args = json.loads(raw_args)
                    tool = self.tool_links.get(name)
                    if tool is None:
                        tool_response = f"Error, there is no tool called {name}"
                    else:
                        tool_response = tool(**args)
                except json.JSONDecodeError as e:
                    print(f"Bad arguments for {name}: {raw_args!r}")
                    raw_args = "{}"
                    tool_response = f"Error, arguments were not valid JSON: {e}"
                except Exception as e:
                    tool_response = f"Error, tool call failed: {type(e).__name__}: {e}"

                tool_response = str(tool_response).encode("utf-8", "replace").decode("utf-8")
                if len(tool_response) > 4000:
                    tool_response = tool_response[:4000] + "\n... (cut short)" # Reduce the tokens tools take up
                                                                               # Specifically useful on tools like
                                                                               # wikipedia_search Adding this note
                                                                               # because it'll likely break something
                                                                               # oneday

                calls.append(ToolCall(id=call_id, type="function", function=Function(name=name, arguments=raw_args)))
                responses.append((name, tool_response, call_id))

            self.append_message_to_history("assistant", msg.get("content") or None, tool_calls=calls)
            for res in responses:
                self.append_message_to_history("tool",  f"{res[0]}: {res[1]}", tool_call_id=res[2])

        # rough guess: 1 token is about 3 characters
        tokens = response.json()["usage"]["total_tokens"] + sum(len(res[1]) for res in responses) // 3
        if tokens > self.CONTEXT_SIZE * self.COMPACT_AT:
            self._summarise_tool_results(max(self.KEEP_TOOL_RESULTS, len(responses)))

        return self.send_and_receive_llm_message()

    def _handle_regular_response(self, response) -> LLMResponse:
        """
        Handles a regular response from the llm, returns a LLMResponse object
        :param response:
        :return LLMResponse: The response  from the llm, usually a reply to the users query along with a status code
        """
        llm_response = response.json()["choices"][0]["message"]["content"]
        self.append_message_to_history("assistant", llm_response)
        if response.json()["usage"]["total_tokens"] > self.CONTEXT_SIZE * self.COMPACT_AT:
            self._compact_history()

        # name the chat the first time it's saved
        title = None
        if data_manager.current not in data_manager.chats:
            first_message = next(m.content for m in self.message_history if m.role == "user")
            events.status.emit("Miku is naming the chat...")
            title = self.create_title_from_llm_call(first_message)

        data_manager.save_data(self.message_history, title)
        return LLMResponse(llm_response, response.status_code)

llm = LLM()
