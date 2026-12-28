# MikuCode

A Claude Code-style assistant that runs on a local model, with a Hatsune Miku theme.
It's a PySide6 chat window around a [llama.cpp](https://github.com/ggml-org/llama.cpp) server, with tool calling.

![MikuCode](example_images/Screenshot_20261226_163016.png)

## Requirements

- Linux
- Python 3.12+
- llama.cpp, built with `setup.sh`
- A GGUF model in `models/`
- Optional: `nvtop`, for the system info tool

## Setup

```bash
./setup.sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Put a model in `models/` and set its path in `config.toml`.

## Run

```bash
./start.sh
```

`install_launcher.sh` adds MikuCode to your app menu.
