"""Conservative CI selection; unknown paths trigger all modules."""
import argparse
import json
import os
import subprocess

TIMING = ["digital","asymmetric","combined","diagnose","reset-timing","skew","refined"]
KEYBOARD = ["keyboard","keyboard-core"]
ALL = ["inventory", *TIMING, *KEYBOARD, "video"]
KEYBOARD_LAYOUT = {"simulation/keyboard/mechanical_layout.csv", "simulation/keyboard/mechanical_layout.py"}
REV10_SCHEMATIC_TOOLS = {
    "tools/build_rev10_keyboard_panel.py", "tools/verify_rev10_keyboard_panel.py",
    "tools/build_rev10_keyboard_interface.py", "tools/verify_rev10_keyboard_interface.py",
    "tools/isa1_kicad_project.py",
    "tools/build_rev10_mainboard.py", "tools/verify_rev10_mainboard.py", "tools/rev10_spare_inventory.py", "tools/rev10_and_consolidation.py", "tools/rev10_single_store_candidate.py", "tools/rev10_direct_store_candidate.py", "tools/rev10_keyboard_reset_candidate.py",
    "tools/build_rev10_video_raster.py", "tools/verify_rev10_video_raster.py",
    "tools/build_rev10_video_output.py", "tools/verify_rev10_video_output.py",
}

def select(paths):
    selected = set()
    for p in paths:
        if p.startswith("docs/") or p in ("AGENTS.md","README.md"):
            continue
        if p in KEYBOARD_LAYOUT:
            selected.update(["inventory", *KEYBOARD])
        elif p in REV10_SCHEMATIC_TOOLS or p.startswith(("hardware/rev10_keyboard_panel/",
                                                        "hardware/rev10_keyboard_interface/",
                                                        "hardware/rev10_mainboard/")):
            selected.add("inventory")
        elif p.startswith("simulation/keyboard/"):
            selected.update(KEYBOARD)
        elif p.startswith("simulation/video/"):
            selected.add("video")
        elif p.startswith("simulation/"):
            selected.update([*TIMING, "keyboard-core", "video"])
        elif p.startswith(".github/workflows/rev10-") and p.endswith(".yml") and p.removeprefix('.github/workflows/rev10-').removesuffix('.yml') in ALL:
            selected.add(p.removeprefix('.github/workflows/rev10-').removesuffix('.yml'))
        else:
            return ALL[:]
    return [m for m in ALL if m in selected]

def manual(raw):
    presets = {"all":ALL,"keyboard-suite":KEYBOARD,"timing-suite":TIMING}
    selected = presets.get(raw, [x.strip() for x in raw.split(",")])
    if not selected or any(x not in ALL for x in selected) or len(set(selected)) != len(selected):
        raise ValueError("Invalid or duplicate module IDs")
    return selected

def changed(before, after):
    if not before or not after or set(before)=={"0"}:
        return None
    try:
        data = subprocess.check_output(["git","diff","--no-renames","--name-only","-z",before,after])
        return [os.fsdecode(p) for p in data.split(b"\0") if p]
    except subprocess.CalledProcessError:
        return None

if __name__ == "__main__":
    raw = os.environ.get("REQUESTED","auto").strip()
    paths = changed(os.environ.get("BEFORE"),os.environ.get("GITHUB_SHA")) if raw=="auto" else None
    selected = (ALL if paths is None else select(paths)) if raw=="auto" else manual(raw)
    print(json.dumps({"mode":raw,"paths":paths,"selected":selected},indent=2))
    with open(os.environ["GITHUB_OUTPUT"],"a") as f:
        print("selected="+json.dumps(selected),file=f)
