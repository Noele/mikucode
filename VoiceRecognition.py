import threading
import time
from pathlib import Path
import sounddevice as sd
from faster_whisper import WhisperModel
import queue
import numpy as np
from GUI.Events import events
from DataManager import data_manager

model_path = Path(data_manager.VOICE_MODEL).resolve()
model = WhisperModel(str(model_path), device="cpu", compute_type="int8", cpu_threads=6)

BLOCK_SIZE = 1600
LOUD = 0.0002
QUIET_BLOCKS_TO_STOP = 10

class VoiceRecognition:
    def __init__(self):
        self.last_toggle = 0
        self.toggle_frequency = 1
        self.blocks: queue.Queue[np.ndarray] = queue.Queue()
        self.thread: threading.Thread | None = None
        self.stop = threading.Event()
        self.is_listening = False

    def set_listening(self, should_listen:bool) -> bool:
        if time.time() < self.last_toggle + self.toggle_frequency:
            return self.is_listening
        self.last_toggle = time.time()

        if should_listen == self.is_listening:
            return self.is_listening

        if should_listen:
            if self.thread and self.thread.is_alive():
                return self.is_listening

            if not self.thread or (self.thread and not self.thread.is_alive()):
                self.stop.clear()
                self.thread: threading.Thread = threading.Thread(target=self._listen, daemon=True)
                self.thread.start()
                return True

        else:
            self.stop.set()
            return False

        return self.is_listening

    def _listen(self):
        self.is_listening = True
        speech: list[np.ndarray] = []
        quiet = 0
        with sd.InputStream(samplerate=16000, channels=1, dtype="float32", blocksize=BLOCK_SIZE, callback=self._on_audio):
            while not self.stop.is_set():
                block = self.blocks.get()
                if np.abs(block).mean() > LOUD:
                    speech.append(block)
                    quiet = 0
                elif speech:
                    speech.append(block)
                    quiet += 1
                    if quiet >= QUIET_BLOCKS_TO_STOP:
                        segments, info = model.transcribe(np.concatenate(speech), beam_size=1, language="en",
                                                          temperature=0, without_timestamps=True,
                                                          condition_on_previous_text=False)
                        for segment in segments:
                            events.prefill.emit(segment.text)
                        speech = []
                        quiet = 0
        self.is_listening = False

    def _on_audio(self, indata: np.ndarray, frames: int, time: object, status: sd.CallbackFlags) -> None:
        """
        Called by sounddevice for every block of microphone audio
        :param indata: The block of samples, one column per channel
        :param frames: How many samples are in the block
        :param time: Timing information for the block
        :param status: Flags set if the audio stream had a problem
        :return: None
        """
        self.blocks.put(indata[:, 0].copy())

voice_recognition = VoiceRecognition()