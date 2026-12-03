import random
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

PKG = "com.varunlegend.zonic"
ACTIVITY = f"{PKG}/.app.MainActivity"
ROUNDS = int(sys.argv[1]) if len(sys.argv) > 1 else 3
STEPS = int(sys.argv[2]) if len(sys.argv) > 2 else 45
NAV_LABELS = ["Library", "Playlists", "Downloads", "You", "YouTube"]
AVOID = re.compile(r"delete|remove|clear|reset|erase|sign out|log out|logout|uninstall|forget|wipe|revoke|disconnect", re.I)
PREFER = re.compile(r"profile track|profile album|profile artist|play|shuffle|next|previous|queue|search|sort|view|grid|list|lyrics|sleep|equalizer|speed", re.I)

rng = random.Random(7)


def adb(*args, timeout=60):
    return subprocess.run(["adb", "shell", *args], capture_output=True, text=True, timeout=timeout).stdout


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
                "area": max(0, x2 - x1) * max(0, y2 - y1),
            }
        )
    return nodes


def tap(x, y):
    adb("input", "tap", str(x), str(y))
    time.sleep(1.2)


def swipe(x1, y1, x2, y2, ms=350):
    adb("input", "swipe", str(x1), str(y1), str(x2), str(y2), str(ms))
    time.sleep(0.8)


def screen_size():
    out = adb("wm", "size")
    match = re.search(r"(\d+)x(\d+)", out)
    return (int(match.group(1)), int(match.group(2))) if match else (1080, 2400)


def tap_label(nodes, label):
    for node in nodes:
        if node["label"].lower() == label.lower():
            tap(node["cx"], node["cy"])
            return True
    return False


def launch():
    adb("am", "start", "-W", "-n", ACTIVITY)
    time.sleep(4)


def alive():
    return bool(adb("pidof", PKG).strip())


def round_journey(index):
    width, height = screen_size()
    seen = set()
    launch()
    for step in range(STEPS):
        if not alive():
            launch()
        nodes = dump_nodes()
        if not nodes:
            adb("input", "keyevent", "KEYCODE_BACK")
            time.sleep(1)
            continue
        if step % 9 == 0:
            for label in NAV_LABELS:
                if tap_label(dump_nodes(), label):
                    break
            continue
        candidates = [n for n in nodes if n["clickable"] and n["label"] and not AVOID.search(n["label"])]
        fresh = [n for n in candidates if n["label"] not in seen]
        preferred = [n for n in fresh if PREFER.search(n["label"])]
        pool = preferred or fresh or candidates
        if pool and step % 5 != 4:
            node = rng.choice(pool)
            seen.add(node["label"])
            tap(node["cx"], node["cy"])
            if step % 7 == 3:
                time.sleep(6)
        elif any(n["scrollable"] for n in nodes):
            swipe(width // 2, int(height * 0.72), width // 2, int(height * 0.3))
            swipe(width // 2, int(height * 0.35), width // 2, int(height * 0.7))
        else:
            adb("input", "keyevent", "KEYCODE_BACK")
            time.sleep(1)
        if step % 11 == 10:
            adb("input", "keyevent", "KEYCODE_BACK")
            time.sleep(1)
    adb("input", "keyevent", "KEYCODE_HOME")
    time.sleep(2)
    print(f"round {index + 1} done, labels seen: {len(seen)}", flush=True)


def main():
    for index in range(ROUNDS):
        round_journey(index)
    launch()
    adb("monkey", "-p", PKG, "--pct-syskeys", "0", "--pct-appswitch", "0", "--pct-nav", "0", "--throttle", "250", "-s", "11", "300", timeout=300)
    time.sleep(3)


if __name__ == "__main__":
    main()
