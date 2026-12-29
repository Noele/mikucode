import json
import os
import subprocess
import tempfile
from pathlib import Path

from DataManager import data_manager
from GUI.Events import events
from DataTypes.ToolResponse import ToolResponse
from Tools.Registry import tool

OUT_DIR = Path.home() / "Music" / "MikuCode"

def _build_request(style:str, lyrics:str, duration:int) -> dict:
    """
    Builds the Yue2Request JSON from the constants at the top of the file
    :return: The request as a dict, ready for json.dumps
    """
    return {
        "style": style,
        "lyrics": lyrics,
        "duration": duration,
        "steps": 32,
        "cot": "full", # "full" = chord-annotated score, "melody" = melody only, "off" = skip the score stage
        "output_format": "wav32",
    }

@tool("Creates a song from a style, lyrics, and duration, and saves it to the users music folder",
        title="The title of the song, short with no punctuation, example: ALABAMA JUBILEE",
        style="The style of the song, what it sounds like, the bpm, the instruments used, the whole vibe of the song",
        lyrics="The lyrics of the song with tags such as [verse], [chorus], [bridge], [outro], each line should have a linebreak, example (\"You ought to see deacon Jones\nWhen he rattles the bones\")",
        duration="The length of the song, if the user does not ask for a specific duration, set this to 360")
def make_song(title:str, style:str, lyrics:str, duration:str) -> ToolResponse:
    """
    Uses YUE to create a song from a style and lyrics
    :param title: The title of the song, short with no punctuation, example: ALABAMA JUBILEE
    :param style: The style of the song, what it sounds like, the bpm, the instruments used, the whole vibe of the song
    :param lyrics: The lyrics of the song with tags such as [verse], [chorus], [bridge], [outro], each line should have a linebreak, example ("You ought to see deacon Jones\nWhen he rattles the bones")
    :param duration: The length of the song in seconds, if the user does not ask for a specific duration, set this to 360
    :return: A message for the LLM, what happened
    """
    events.tool.emit("Make Song", f"Attempting to make a song")

    for path in (Path(data_manager.MUSIC_SYNTH_PATH), Path(data_manager.MUSIC_LM_MODEL), Path(data_manager.MUSIC_VAE_MODEL)):
        if not path.is_file():
            return ToolResponse(message="YUE is not set up in the users config file, tell them that they need to add YUE synth, model, and vae model into their config and models folder")

    music_synth_path = Path(data_manager.MUSIC_SYNTH_PATH).resolve()
    music_lm_model = Path(data_manager.MUSIC_LM_MODEL).resolve()
    music_vae_model = Path(data_manager.MUSIC_VAE_MODEL).resolve()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    workdir = Path(tempfile.mkdtemp(prefix="yue-song-"))

    if not isinstance(style, str) or not style.strip():
        return ToolResponse(message="Style must be a non-empty string")

    if not isinstance(lyrics, str):
        return ToolResponse(message="Lyrics must be a string")

    if not isinstance(title, str) or not title.strip():
        return ToolResponse(message="Title must be a string and not empty")

    if not all(part.isalpha() for part in title.split()):
        return ToolResponse(message="Title must only contain letters with no symbols")

    out_path = OUT_DIR / f"{title}.wav"

    if not isinstance(duration, str) or duration == "" or not duration.isdigit():
        return ToolResponse(message="Duration must be a string of a whole number such as \"360\"")

    duration = int(duration)

    if os.path.exists(out_path):
        return ToolResponse(message="A song with that name already exists in the users music folder")

    env = dict(os.environ)
    lib_dir = str(music_synth_path.parent)

    env["LD_LIBRARY_PATH"] = lib_dir + (os.pathsep + env["LD_LIBRARY_PATH"] if env.get("LD_LIBRARY_PATH") else "")

    events.tool.emit("Make Song", f"Generating song")
    try:
        result = subprocess.run(
            [music_synth_path, "--model", str(music_lm_model), "--vae", str(music_vae_model),
             "--request", "/dev/stdin", "--out", str(out_path), "--device", data_manager.MUSIC_DEVICE],
            input=json.dumps(_build_request(style, lyrics, duration)), text=True, cwd=str(workdir), env=env, timeout=900
        )
    except subprocess.TimeoutExpired:
        return ToolResponse(message="Song generation timed out")
    except OSError as e:
        return ToolResponse(message=f"Could not generate the song: {e}")

    if result.returncode != 0:
        return ToolResponse(message=f"make_song failed (exit {result.returncode}) tell the user that the music tool may be unavailable and to try again later")

    if not out_path.is_file() or out_path.stat().st_size == 0:
        return ToolResponse(message="make song failed to produce a valid WAV file, there may be an issue with writing to that file")

    return ToolResponse(message=f"Successfully wrote song and saved it to {out_path}, tell the user what you made, the lyrics and description", files=[str(out_path)])
