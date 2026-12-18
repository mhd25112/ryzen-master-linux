"""Command and result validation for the packaged Linux stress worker."""

import json
import os
import sys
from pathlib import Path

HERE = (
    Path(sys.executable).resolve().parent.parent / "lib/ryzen-master"
    if __spec__ is not None and __spec__.origin == "frozen"
    else Path(__file__).resolve().parent
)
WORKER = HERE / "rm-stress"
MODES = ("mixed", "cpu", "ram")


def available():
    return "Native CPU and RAM" if os.access(WORKER, os.X_OK) else ""


def command(choice, duration, thread, cpus):
    if type(choice) is not int or choice not in range(len(MODES)):
        raise ValueError("Invalid workload.")
    if type(duration) is not int or not 1 <= duration <= 600:
        raise ValueError("Choose a duration between 1 and 600 seconds.")
    if (
        not cpus
        or thread is not None
        and (type(thread) is not int or not 0 <= thread < 1024 or thread not in cpus)
    ):
        raise ValueError("Logical CPU unavailable.")
    if not available():
        raise ValueError("The native stress worker is missing. Reinstall the application.")
    return [str(WORKER), MODES[choice], str(duration), "all" if thread is None else str(thread)]


def passed(rc, output):
    try:
        result = json.loads(output)
    except (ValueError, TypeError):
        return False
    return (
        rc == 0
        and isinstance(result, dict)
        and result.get("passed") is True
        and type(result.get("workers")) is int
        and 0 < result["workers"] <= 1024
        and type(result.get("rounds")) is int
        and result["rounds"] >= result["workers"]
    )
