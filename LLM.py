from DataTypes.ToolResponse import ToolResponse
from Tools.Registry import create_tool_definitions, get_tool_from_name, needs_approval, can_always_allow, format_arguments
from DataTypes.LLMResponse import LLMResponse
from DataTypes.Message import Message, ToolCall, Function
from DataManager import data_manager
from GUI.Events import events
from dataclasses import asdict

import time
import json
import requests
import subprocess
import atexit
import uuid
import ctypes
import signal
from VoiceRecognition import voice_recognition

def die_with_parent():
    """
    Linux only: stops the server if MikuCode dies, even if it's force killed
    """
    PR_SET_PDEATHSIG = 1
    ctypes.CDLL("libc.so.6").prctl(PR_SET_PDEATHSIG, signal.SIGTERM)

class LLM:
    """
    Main LLM class, handles sending and receiving messages, tool calls
    """

    COMPACT_AT = 0.7  # Summarise when 70% full
    KEEP_TURNS = 3 # How many user message turns to leave intact
    KEEP_TOOL_RESULTS = 3 # Same as turns, but for tools
    SUMMARY_MESSAGE_CHARS = 2000  # Longest a single message may be when it's sent to the summariser
    MAX_TOOL_CALLS = 30

    def __init__(self):
        self.message_history = data_manager.load_data()
        self.tools = create_tool_definitions()
        self.tool_call_count = 0

        command = [
            data_manager.SERVER_PATH,
            "-m", data_manager.MODEL_PATH,
            "--device", data_manager.DEVICE, *data_manager.FLAGS
        ]

        self.process = subprocess.Popen(
            command + ["--port", data_manager.SERVER_PORT, "-c", str(data_manager.CONTEXT_SIZE),
                       "-np", "1"],
            stdout=None,
            stderr=None,
            preexec_fn=die_with_parent,
            env=data_manager.SERVER_ENV,
        )

        atexit.register(self.cleanup)
        self.stop_requested = False



    def _summarise_tool_results(self, keep=3):
        """
        Replaces old tool results with short summaries to free up context
        :param keep: How many of the newest results to leave alone
        """
        question = [m.content for m in self.message_history if m.role == "user" and not m.hidden][-1]
        tool_messages = [m for m in self.message_history if m.role == "tool"]

        for message in tool_messages[:-keep]:
            # skip ones that are already short, or already summarised
            if len(message.content) < 600 or message.content.startswith("[Summary]"):
                continue

            events.status.emit("Miku is summarising old tool results...")
            try:
                resp = requests.post(
                    data_manager.SERVER_URL,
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

    def _last_summary_index(self) -> int:
        """
        Finds the newest summary in the history. Everything before it is covered by that summary
        :return: The index of the newest "summary" message, or 0 if the chat has never been summarised
        """
        for i in range(len(self.message_history) - 1, 0, -1):
            if self.message_history[i].role == "summary":
                return i
        return 0

    def _compact_history(self):
        """
        Summarises the older messages. Nothing is removed from the message history, the summary is added as a
        message under the "summary" role, and _build_message_history only sends it plus the messages after it
        """
        last_summary = self._last_summary_index()
        start = last_summary + 1  # the first message that isn't covered by a summary yet
        user_indexes = [i for i, m in enumerate(self.message_history) if i >= start and m.role == "user" and not m.hidden]
        if len(user_indexes) <= self.KEEP_TURNS:
            return

        cut = user_indexes[-self.KEEP_TURNS]
        old_summary = self.message_history[last_summary].content if last_summary else ""
        transcript = "\n".join(
            f"{m.role}: {m.content[:self.SUMMARY_MESSAGE_CHARS]}{' ... (shortened)' if len(m.content) > self.SUMMARY_MESSAGE_CHARS else ''}"
            for m in self.message_history[start:cut] if m.content)

        events.status.emit("Miku is summarising the chat...")
        try:
            resp = requests.post(
                data_manager.SERVER_URL,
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
            self.message_history.insert(cut, Message("summary", summary, None, None, True))

    def _build_message_history(self) -> list[dict]:
        """
        Builds the message history from the "Message" list, formatted correctly for the HTTP request
        :return: List of message dicts
        """
        # refresh the system prompt, so remember/forget show up straight away
        prompt = data_manager.get_system_message()["content"]
        self.message_history[0].content = prompt

        # the model gets the system prompt with the newest summary, then only the messages after that summary
        last_summary = self._last_summary_index()
        system = self.message_history[0]
        if last_summary:
            summary = self.message_history[last_summary].content
            system = Message("system", f"{prompt}\n\nSummary of the conversation so far:\n{summary}", None, None)

        internal_message_history = []
        for message in [system] + self.message_history[last_summary + 1:]:
            if message.role not in ["user", "assistant", "system", "tool"]:
                continue
            if message.role == "assistant" and not message.content and not message.tool_calls:
                continue
            fields = asdict(message)
            fields.pop("hidden")  # only for the GUI, the server doesn't need it
            internal_message_history.append({k: v for k, v in fields.items() if v is not None})
        return internal_message_history

    def cleanup(self):
        """
        Terminates the LLM process and then waits for it to cleanly shutdown
        :return:
        """
        self.process.terminate()
        try:
            self.process.wait(timeout=30)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()

    def append_message_to_history(self, role, message:str, tool_call_id=None, tool_calls=None, hidden=False) -> None:
        """
        Appends a message to the message history, does not prompt the llm to respond
        :param role: The role of the entity (asssistant/tool/user)
        :param message: The message content to be appended
        :param tool_call_id: Optionally a tool call id for cross-referencing tool responses
        :param tool_calls: Optionally which tools has been invoked during the message
        :param hidden: Optionally keeps the message out of the chat window, the llm still sees it
        :return:
        """
        self.message_history.append(Message(role, message, tool_call_id, tool_calls, hidden))

    def _check_server_health(self) -> bool:
        """
        Checks the servers health
        :return: True if the model is loaded
        """
        try:
            resp = requests.get(f"http://localhost:{data_manager.SERVER_PORT}/health", timeout=5)
        except (requests.Timeout, requests.ConnectionError):
            return False
        try:
            data = resp.json()
        except requests.exceptions.JSONDecodeError:
            return False
        if isinstance(data, dict) and "status" in data and data["status"] == "ok":
            return True
        return False

    def _stream_chat(self, request_data: dict) -> dict:
        """
        Sends the chat to the server as a streamed request and reads the reply as it's generated. Each piece of
        text is emitted through events.token. If stop_requested is set while the reply is coming in, reading
        stops and the connection is closed, which makes the server abort generation
        :param request_data: The chat request, exactly as for a normal request. "stream" options are added here
        :return: The reply rebuilt into the shape of a non-streamed server response ("choices" holding the message,
                 and "usage"), so the handlers don't need to know it was streamed. "usage" is zero if the server
                 sent none. If the user stopped it, the message is the text received so far ending in
                 "(stopped by the user)", and any tool calls are dropped
        :raises Exception: If the server answers with an error status, or reports an error mid-reply
        """
        request_data = {**request_data, "stream": True, "stream_options": {"include_usage": True}}
        content = ""
        tool_calls = {}  # position in the reply -> {"name", "arguments"}
        usage = {"total_tokens": 0}

        with requests.post(data_manager.SERVER_URL, json=request_data, stream=True, timeout=(10, 120)) as resp:
            if resp.status_code != 200:
                raise Exception(f"Errored with response code {resp.status_code}: {resp.text}")
            resp.encoding = "utf-8"  # the server sends no charset, and without one iter_lines returns bytes
            # chunk_size=1 because the default waits for 512 bytes before returning, which holds the text back
            for line in resp.iter_lines(chunk_size=1, decode_unicode=True):
                if self.stop_requested:
                    break  # leaving the with-block closes the connection, which tells the server to stop
                if not line or not line.startswith("data: "):
                    continue
                data = line[len("data: "):]
                if data == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                except json.JSONDecodeError as e:
                    raise Exception(f"The server has sent malformed data, something is critically wrong, the server is likely broken in some way: {e}") from e

                if "error" in chunk:
                    raise Exception(f"The server failed while replying: {chunk['error']}")
                if chunk.get("usage"):
                    usage = chunk["usage"]
                if not chunk.get("choices"):
                    continue
                delta = chunk["choices"][0]["delta"]
                if delta.get("content"):
                    content += delta["content"]
                    events.token.emit(delta["content"])
                # a tool call arrives in fragments that share an index, with the name and the JSON
                # arguments each added to piece by piece
                for piece in delta.get("tool_calls") or []:
                    call = tool_calls.setdefault(piece["index"], {"name": "", "arguments": ""})
                    function = piece.get("function", {})
                    call["name"] += function.get("name") or ""
                    call["arguments"] += function.get("arguments") or ""

        message = {"role": "assistant", "content": content or None}
        if self.stop_requested:
            message["content"] = (content + "\n\n(stopped by the user)").strip()
        elif tool_calls:
            # a tool with no arguments may stream none, and "" isn't valid JSON
            message["tool_calls"] = [{"type": "function", "function": {"name": c["name"], "arguments": c["arguments"] or "{}"}} for _, c in sorted(tool_calls.items())]

        return {"choices": [{"message": message}], "usage": usage}

    def send_and_receive_llm_message(self, role=None, message=None) -> LLMResponse | None:
        """
        Prompts the LLM to generate a response, also optionally appends a new message to the history
        :param role: The user that is sending a message, usually tool/user
        :param message: The message to be appended to the history
        :return: Either a response message from the LLM, or None
        """
        events.status.emit("Miku is thinking...")
        if role and message:
            self.append_message_to_history(role, message)

        if role == "user":
            self.tool_call_count = 0
            self.stop_requested = False
        else:
            if self.stop_requested:
                self.append_message_to_history("assistant", "The user stopped me.")
                return LLMResponse("Stopped.", 200)

        request_data = {"messages": self._build_message_history(), "temperature": 0.7,}

        if self.tool_call_count < self.MAX_TOOL_CALLS:
            request_data["tools"] = self.tools

        request_time = time.time()
        while not self._check_server_health():
            if request_time + 60 < time.time():
                raise Exception("The model seems to be failing to load after 60 seconds, restart MikuCode")
            time.sleep(1)

        reply = self._stream_chat(request_data)
        events.context_used.emit(reply["usage"]["total_tokens"], data_manager.CONTEXT_SIZE)

        if reply["choices"][0]["message"].get("tool_calls"):
            return self._handle_tool_call(reply)
        return self._handle_regular_response(reply)

    def create_title_from_llm_call(self, prompt: str) -> str:
        """
        Creates a short title from the first message of a chat
        :param prompt: The first message the user sent
        :return: The title, or the start of the first message if the model gave none
        """
        try:
            response = requests.post(
                data_manager.SERVER_URL,
                json={
                    "messages": [{"role": "user",
                                  "content": f"Write a title of 2 to 5 words for a chat that starts with the message below. Reply with only the title.\n\n{prompt[:1000]}"}],
                    "temperature": 0.3,
                    "max_tokens": 2000,
                },
                timeout=120,
            )
            response.raise_for_status()
            title = response.json()["choices"][0]["message"]["content"]
            title = title.strip().strip('"*')[:60]
        except requests.exceptions.Timeout:
            print("create_title_from_llm_call timed out asking the LLM for a title. using a truncated prompt instead.")
            title = prompt.strip()[:60]
        except Exception as e:
            print(f"Could not create a title, using a truncated prompt instead, error: {e}")
            title = prompt.strip()[:60]

        return title or prompt.strip()[:60] or "new set"

    def _handle_tool_call(self, response: dict) -> LLMResponse | None:
        """
        Handles an llm tool call
        :param response: The reply from _stream_chat, containing the tool calls
        :return: The llm's reply once the tool results have been sent back to it
        """
        msg = response["choices"][0]["message"]
        if msg.get("content") and msg["content"].strip():
            events.message.emit("Miku", msg["content"])
        calls = []
        responses = []
        files = []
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
                    elif self.stop_requested:
                        tool_response = "skipped, the user stopped you"
                    elif needs_approval(name) and not events.ask_approval(name, format_arguments(args), can_always_allow(name)):
                        tool_response = "The user declined to run this tool. Tell them, and don't try it again unless they ask"
                    else:
                        tr:ToolResponse = tool(**args)
                        tool_response = tr.message
                        files += tr.files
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
        tokens = response["usage"]["total_tokens"] + sum(len(res[1]) for res in responses) // 3
        if tokens > data_manager.CONTEXT_SIZE * self.COMPACT_AT:
            self._summarise_tool_results(max(self.KEEP_TOOL_RESULTS, len(responses)))

        for file in files:
            self.append_message_to_history(role="file", message=file, hidden=False)
            events.file.emit(file)

        return self.send_and_receive_llm_message()

    def _handle_regular_response(self, response: dict) -> LLMResponse:
        """
        Handles a regular response from the llm, returns a LLMResponse object
        :param response: The reply from _stream_chat
        :return LLMResponse: The response  from the llm, usually a reply to the users query along with a status code
        """
        llm_response = response["choices"][0]["message"]["content"]
        self.append_message_to_history("assistant", llm_response)
        if response["usage"]["total_tokens"] > data_manager.CONTEXT_SIZE * self.COMPACT_AT:
            self._compact_history()

        # name the chat the first time it's saved
        title = None
        if data_manager.current not in data_manager.chats:
            first_message = next(m.content for m in self.message_history if m.role == "user")
            events.status.emit("Miku is naming the chat...")
            title = self.create_title_from_llm_call(first_message)

        data_manager.save_data(self.message_history, title)
        return LLMResponse(llm_response, 200)

llm = LLM()
