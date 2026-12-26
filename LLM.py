import json

from DataTypes.LLMResponse import LLMResponse
from DataTypes.Message import Message, ToolCall, Function
from DataManager import data_manager

import requests
import subprocess
import atexit
import uuid
from GUI.Events import events
from dataclasses import asdict
import os
import ctypes
import signal
from Tools.Registry import create_tool_definitions, get_tool_from_name, needs_approval, can_always_allow

def die_with_parent():
    """
    Linux only: stops the server if MikuCode dies, even if it's force killed
    """
    PR_SET_PDEATHSIG = 1
    ctypes.CDLL("libc.so.6").prctl(PR_SET_PDEATHSIG, signal.SIGTERM)

class LLM:
    SERVER_PORT = "8080"
    SERVER_URL = f"http://localhost:{SERVER_PORT}/v1/chat/completions"
    CONTEXT_SIZE = 16384
    COMPACT_AT = 0.7  # Summarise when 70% full
    KEEP_TURNS = 3 # How many messages to leave intact
    KEEP_TOOL_RESULTS = 3 # Same as turns, but for tools

    MAX_TOOL_CALLS = 30
    USE_AMD = True
    AMD_DEVICE = "Vulkan1"

    """
    Main LLM class, handles sending and receiving messages, tool calls
    """
    def __init__(self):
        self.message_history = data_manager.load_data()
        self.tools = create_tool_definitions()
        self.tool_call_count = 0
        if self.USE_AMD:
            command = [
                "./llama-vulkan/llama-server",
                "-m", "./models/qwen3.5-4b.gguf",
                # "-m", "./models/NVIDIA-Nemotron-Labs-Dory2.0-4B-BF16.gguf", # Testing new model, ignore
                "--device", self.AMD_DEVICE, "-ngl", "99",
                "-fa", "on", "-ctk", "q8_0", "-ctv", "q8_0", "-ub", "256"
            ]
        else:
            command = [
                "./llama.cpp/build/bin/llama-server",
                "-m", "./models/Qwen3.5-9B-Q4_K_M.gguf"
                # "-m", "./models/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf"
            ]

        env = os.environ.copy()
        env.pop("VK_LOADER_DRIVERS_SELECT", None)

        self.process = subprocess.Popen(
            command + ["--port", self.SERVER_PORT, "-c", str(self.CONTEXT_SIZE),
                       "-np", "1", "--load-mode", "none"],
            # stdout=subprocess.DEVNULL,
            # stderr=subprocess.DEVNULL
            stdout=None,
            stderr=None,
            preexec_fn=die_with_parent,
            env=env,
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
                    self.SERVER_URL,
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
                self.SERVER_URL,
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
        # refresh the system prompt, so remember/forget show up straight away
        prompt = data_manager.get_system_message()["content"]
        summary = self.message_history[0].content.partition("Summary of the conversation so far:\n")[2]
        self.message_history[0].content = f"{prompt}\n\nSummary of the conversation so far:\n{summary}" if summary else prompt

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

        if role == "user":
            self.tool_call_count = 0

        request_data = {"messages": self._build_message_history(), "temperature": 0.7,}
        if self.tool_call_count < self.MAX_TOOL_CALLS:
            request_data["tools"] = self.tools

        resp = requests.post(
            self.SERVER_URL,
            json=request_data,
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
                self.SERVER_URL,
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
                self.tool_call_count += 1
                name = call["function"]["name"]
                raw_args = call["function"]["arguments"]
                call_id = str(uuid.uuid4())
                events.status.emit(f"Miku is using {name}...")

                try:
                    args = json.loads(raw_args)

                    tool = get_tool_from_name(name)
                    if tool is None:
                        tool_response = f"Error, there is no tool called {name}"
                    elif needs_approval(name) and not events.ask_approval(name, json.dumps(args, indent=2, ensure_ascii=False), can_always_allow(name)):
                        tool_response = "The user declined to run this tool. Tell them, and don't try it again unless they ask"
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
