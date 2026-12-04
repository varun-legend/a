import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

PKG = "com.varunlegend.zonic"
ACTIVITY = f"{PKG}/.app.MainActivity"
ROUNDS = int(sys.argv[1]) if len(sys.argv) > 1 else 3
NAV_LABELS = ["Library", "Playlists", "Downloads", "You", "YouTube"]
PROFILE_TRACK = re.compile(r"^Profile Track \d+", re.I)


def adb(*args, timeout=60):
    return subprocess.run(
        ["adb", "shell", *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    ).stdout


def dump_nodes():
    adb("uiautomator", "dump", "/sdcard/window.xml")
    xml = adb("cat", "/sdcard/window.xml")
    start = xml.find("<?xml")
    if start < 0:
        return []

    try:
        root = ET.fromstring(xml[start:].strip())
    except ET.ParseError:
        return []

    nodes = []
    for node in root.iter("node"):
        if node.get("package") != PKG:
            continue

        label = (node.get("text") or node.get("content-desc") or "").strip()
        match = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", node.get("bounds") or "")
        if not match:
            continue

        x1, y1, x2, y2 = map(int, match.groups())
        nodes.append(
            {
                "label": label,
                "clickable": node.get("clickable") == "true",
                "scrollable": node.get("scrollable") == "true",
                "cx": (x1 + x2) // 2,
                "cy": (y1 + y2) // 2,
            }
        )

    return nodes


def tap_node(node):
    adb("input", "tap", str(node["cx"]), str(node["cy"]))
    time.sleep(1.5)


def tap_label(label):
    node = next(
        (
            node
            for node in dump_nodes()
            if node["clickable"] and node["label"].casefold() == label.casefold()
        ),
        None,
    )
    if node is None:
        return False

    tap_node(node)
    return True


def screen_size():
    out = adb("wm", "size")
    match = re.search(r"(\d+)x(\d+)", out)
    return (int(match.group(1)), int(match.group(2))) if match else (1080, 2400)


def exercise_scroll():
    nodes = dump_nodes()
    if not any(node["scrollable"] for node in nodes):
        return

    width, height = screen_size()
    swipe(
        width // 2,
        int(height * 0.74),
        width // 2,
        int(height * 0.32),
    )
    swipe(
        width // 2,
        int(height * 0.34),
        width // 2,
        int(height * 0.72),
    )


def swipe(x1, y1, x2, y2, ms=350):
    adb("input", "swipe", str(x1), str(y1), str(x2), str(y2), str(ms))
    time.sleep(1)


def launch():
    adb("am", "start", "-W", "-n", ACTIVITY)
    time.sleep(4)


def visit_tab(label):
    if not tap_label(label):
        raise RuntimeError(f"Could not find the {label} navigation tab")

    time.sleep(2)
    exercise_scroll()
    print(f"Visited {label}", flush=True)


def run_round(index):
    launch()
    for label in NAV_LABELS:
        visit_tab(label)

    visit_tab("Library")
    print(f"Journey round {index + 1}/{ROUNDS} complete", flush=True)


def play_profile_track():
    deadline = time.monotonic() + 60

    while time.monotonic() < deadline:
        node = next(
            (
                node
                for node in dump_nodes()
                if node["clickable"] and PROFILE_TRACK.search(node["label"])
            ),
            None,
        )
        if node is not None:
            tap_node(node)
            time.sleep(10)
            print(f"Started fixture playback: {node['label']}", flush=True)
            return

        time.sleep(2)

    raise RuntimeError("Profile fixture tracks did not appear in the Library")


def main():
    for index in range(ROUNDS):
        run_round(index)

    if not tap_label("Library"):
        raise RuntimeError("Could not return to Library for playback profiling")

    time.sleep(2)
    play_profile_track()


if __name__ == "__main__":
    main()
