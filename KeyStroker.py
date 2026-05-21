import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import re
from datetime import datetime


# ── Config loader ─────────────────────────────────────────────────────────────

def load_config(config_path="keystroker_config.txt"):
    """
    Parse a KeyStroker config file and return a dict with keys:
        'log_file'      str
        'key_map'       dict[int, str]
        'desired_order' list[str]
    """
    config = {
        "log_file": "Input_Log_0.txt",
        "key_map": {},
        "desired_order": [],
    }

    section = None

    with open(config_path, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()

            # Skip blanks and comments
            if not line or line.startswith("#"):
                continue

            # Section headers
            if line == "[KEY_MAP]":
                section = "key_map"
                continue
            if line == "[DESIRED_ORDER]":
                section = "desired_order"
                continue

            # Top-level key=value (before any section header)
            if section is None:
                if "=" in line:
                    key, _, value = line.partition("=")
                    key, value = key.strip(), value.strip()
                    # Strip surrounding quotes from the path if present
                    value = value.strip('"').strip("'")
                    if key.upper() == "LOG_FILE":
                        config["log_file"] = value
                continue

            # Inside [KEY_MAP]
            if section == "key_map":
                if "=" in line:
                    code_str, _, label = line.partition("=")
                    try:
                        config["key_map"][int(code_str.strip())] = label.strip()
                    except ValueError:
                        pass  # skip malformed lines
                continue

            # Inside [DESIRED_ORDER]
            if section == "desired_order":
                config["desired_order"].append(line)

    return config


# ── Input log parser ──────────────────────────────────────────────────────────

def parse_input_log(filename, key_map=None):
    """
    Parse an input log file and extract key and mouse events with timestamps.
    Supports detection of primary (left) and secondary (right) mouse clicks.

    key_map: dict[int, str] mapping VK codes to display names.
             Falls back to an empty dict if not provided.
    """
    if key_map is None:
        key_map = {}

    data = []
    start_time = None

    with open(filename, "r", encoding="utf-8") as f:
        for line in f:
            # Match timestamps like "10-13-2025 14:53:12,123"
            ts_match = re.search(r"\d{2}-\d{2}-\d{4} \d{2}:\d{2}:\d{2},\d{3}", line)
            if not ts_match:
                continue
            ts_str = ts_match.group(0)
            ts = datetime.strptime(ts_str, "%m-%d-%Y %H:%M:%S,%f")

            if start_time is None:
                start_time = ts

            elapsed_ms = int((ts - start_time).total_seconds() * 1000)

            # Match keyboard events
            key_match = re.search(r"Key (Down|Up): \((\d+),", line)
            if key_match:
                action_type = key_match.group(1)
                key_code = int(key_match.group(2))
                key_name = key_map.get(key_code, f"Key{key_code}")
                event = "KeyDown" if action_type == "Down" else "KeyUp"
                data.append((elapsed_ms, event, key_name))
                continue

            # Match mouse button events (primary or secondary)
            mouse_match = re.search(
                r"Game Command: (\d+) \(COMMAND_MOUSE_(PRIMARY|SECONDARY)_(DOWN|UP)\)",
                line,
            )
            if mouse_match:
                mouse_side = mouse_match.group(2)
                mouse_action = mouse_match.group(3)
                event = "MouseDown" if mouse_action == "DOWN" else "MouseUp"
                button = "Left" if mouse_side == "PRIMARY" else "Right"
                data.append((elapsed_ms, event, button))
                continue

    return data


# ── Timeline plotter ──────────────────────────────────────────────────────────

def plot_input_timeline(data, desired_order=None):
    """
    Plot a visual timeline of keystrokes and mouse clicks.

    desired_order: list[str] controlling which keys appear and their row order.
                   Falls back to an empty list if not provided.
    """
    if desired_order is None:
        desired_order = []

    # Map keys to rows in the plot
    key_dict = {key: idx for idx, key in enumerate(desired_order)}
    press_times = {}
    events = []

    # Process parsed data into start-end intervals
    for timestamp, action, key in data:
        if key not in key_dict:
            continue

        if action in ["KeyDown", "MouseDown"]:
            if key in press_times:
                start_time = press_times[key]
                end_time = timestamp
                row = key_dict[key]
                events.append((start_time, end_time, key, row))
            press_times[key] = timestamp
        elif action in ["KeyUp", "MouseUp"]:
            if key in press_times:
                start_time = press_times[key]
                end_time = timestamp
                row = key_dict[key]
                events.append((start_time, end_time, key, row))
                del press_times[key]

    # Close any unclosed presses
    final_timestamp = max([d[0] for d in data])
    for key, start_time in press_times.items():
        if key in key_dict:
            row = key_dict[key]
            events.append((start_time, final_timestamp, key, row))

    # --- Plot setup ---
    fig, ax = plt.subplots(figsize=(12, 6))
    colors = plt.cm.tab20(range(len(desired_order)))
    line_height = 0.8

    for start_time, end_time, key, row in events:
        rect = mpatches.Rectangle(
            (start_time, row - line_height / 2),
            end_time - start_time,
            line_height,
            color=colors[row],
            alpha=0.9,
        )
        ax.add_patch(rect)

    # Labels and limits
    ax.set_yticks(list(key_dict.values()))
    ax.set_yticklabels(list(key_dict.keys()))
    ax.set_xlabel("Time (ms)")
    ax.set_ylabel("Keys/Buttons")
    ax.set_title("Keystroke and Mouse Interaction Timeline")
    ax.set_ylim(-1, len(desired_order))
    ax.set_xlim(min([d[0] for d in data]), final_timestamp + 100)

    # Legend
    handles = [
        mpatches.Patch(color=colors[row], label=key)
        for key, row in key_dict.items()
        if key in desired_order
    ]
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(1, 1), title="Keys/Buttons")

    plt.tight_layout()
    plt.show()


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    cfg = load_config("keystroker_config.txt")
    data = parse_input_log(cfg["log_file"], key_map=cfg["key_map"])
    plot_input_timeline(data, desired_order=cfg["desired_order"])