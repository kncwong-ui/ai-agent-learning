"""Troubleshooting log: saves each agent session to a local text file, one per day and station.
Writes only to troubleshooting_log/ on this computer. Never to the PLC or the drive."""
from datetime import datetime
from pathlib import Path

LOG_DIR = Path(__file__).parent / "troubleshooting_log"


def log_path(station, now=None, log_dir=None):
    """One file per day and station, e.g. troubleshooting_log/2026-12-08_ST04.md"""
    now = now or datetime.now()
    log_dir = log_dir or LOG_DIR
    log_dir.mkdir(exist_ok=True)
    name = station.strip().upper().replace(" ", "") or "UNKNOWN"
    return log_dir / f"{now:%Y-%m-%d}_{name}.md"


def save_entry(path, heading, text, now=None):
    """Append one entry (question, answer or outcome) with the time."""
    now = now or datetime.now()
    new = not path.exists()
    with open(path, "a") as f:
        if new:
            f.write(f"# Troubleshooting log: {path.stem}\n")
        f.write(f"\n## {now:%H:%M} {heading}\n\n{text.strip()}\n")
