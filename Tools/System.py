import shutil
import sys
import subprocess
import json
import platform
from DataTypes.ToolResponse import ToolResponse
from Tools.Registry import tool

from GUI.Events import events

@tool("Gets live info about the user's PC: each GPU's temperature, load, power and VRAM use, plus the CPU name and OS")
def get_system_info() -> ToolResponse:
    """
    Gets live info about the user's PC: each GPU's temperature, load, power and VRAM use, plus the CPU name and OS
    :return str: Info about the users system
    """
    events.tool.emit("Get System Info", f"Fetching the systems information")

    if sys.platform != "linux":
        return ToolResponse(message=f"This tool is only available on linux")

    if not shutil.which("nvtop"):
        return ToolResponse(message=f"nvtop is not installed, inform the user that if they wish for you to have access to their system info, they need to install it")

    # GPU INFO
    try:
        response = subprocess.run(["nvtop", "--snapshot"], capture_output=True, text=True, timeout=15)
    except subprocess.TimeoutExpired:
        return ToolResponse(message="nvtop timed out.")

    if response.returncode != 0:
        return ToolResponse(message="Failed to get the systems info, nvtop failed to run")

    output = response.stdout
    if output == "":
        return ToolResponse(message="nvtop failed to return anything")

    try:
        data = json.loads(output)
    except json.JSONDecodeError:
        return ToolResponse(message="nvtop returned malformed data")

    out = ""
    if not isinstance(data, dict):
        return ToolResponse(message="nvtop failed to produce json data, inform the user that system info is unobtainable at the moment")

    if not "devices" in data:
        return ToolResponse(message="There are no devices in the data, nvtop may not be able to see them or none are connected")

    if not isinstance(data["devices"], list):
        return ToolResponse(message="nvtop has produces a malformed devices list, inform the user that system info is unobtainable at the moment")

    for i, device in enumerate(data["devices"]):

        out += f"GPU {i}: "
        device_name = "Unknown Device"
        if "device_name" in device:
            device_name = device["device_name"]
        out += f"{device_name}, "

        if "integrated_graphics" in device:
            out += f"Is integrated graphics?: {True if device["integrated_graphics"] == 1 else False}, "

        if "temp" in device:
            out += f"Temperature: {round(device["temp"] / 1000 - 273.15)}°C, "

        if "power_draw" in device:
            out += f"Power Draw: {device["power_draw"] / 1000}W, "

        if "mem_total" in device:
            out += f"Total Memory: {(device["mem_total"] / 2**30 ):.1f}GiB, "

        if "mem_used" in device:
            out += f"Memory Used: {(device["mem_used"] / 2**30):.1f}GiB, "

        if "mem_free" in device:
            out += f"Memory Free: {(device["mem_free"] / 2**30):.1f}GiB, "

        if "gpu_util" in device:
            out += f"GPU Load: {device["gpu_util"]}%"

        out += "\n"

    # CPU INFO
    try:
        response = subprocess.run(["cat", "/proc/cpuinfo"], capture_output=True, text=True, timeout=15)
    except subprocess.TimeoutExpired:
        return ToolResponse(message="failed to read the contents of /proc/cpuinfo")

    if response.returncode != 0:
        return ToolResponse(message="Failed to get the systems info, \"cat /proc/cpuinfo\" failed to run")

    output = response.stdout
    if output == "":
        return ToolResponse(message="\"cat /proc/cpuinfo\" failed to return anything")

    cpu_names = [i for i, x in enumerate(output.splitlines()) if x.startswith("model name")]

    if not cpu_names or len(cpu_names) == 0:
        return ToolResponse(message="cpu name not found within /proc/cpuinfo")

    cpu_name = output.splitlines()[cpu_names[0]]

    # General System info
    my_system = platform.uname()

    out += f"System: {my_system.system}\n"
    out += f"Node Name: {my_system.node}\n"
    out += f"Release: {my_system.release}\n"
    out += f"Machine: {my_system.machine}\n"
    out += f"Processor: {cpu_name.replace("model name	:", "").strip()}\n"
    return ToolResponse(message=out)
