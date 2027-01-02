from pathlib import Path
from pump_live import READ_NODES
from pump_agent import tools

HERE = Path(__file__).parent
PUMP_FILES = ["pump_live.py", "pump_history.py", "pump_agent.py",
              "pump_faults.py", "pump_symptoms.py", "pump_info.py", "pump_changes.py",
              "pump_detector.py", "pump_frequencies.py", "pump_spectrum.py"]
WRITE_CALLS = ["write_value", "set_value", "write_attribute", "call_method"]
COMMAND_WORDS = ["Cmd", "PB", "Reset", "Start", "Stop"]
ALLOWED_TOOLS = {"read_pump_status", "recent_alarm_events", "decode_fault_word",
                 "list_symptoms", "read_pump_info", "read_change_log", "lookup_frequency", "spectrum_report"}


def test_no_command_nodes_are_read():
    for label, node in READ_NODES.items():
        for word in COMMAND_WORDS:
            assert word not in node, f"{label} -> {node} looks like a command node"


def test_no_write_calls_in_pump_code():
    for name in PUMP_FILES:
        code = (HERE / name).read_text()
        for call in WRITE_CALLS:
            assert call not in code, f"{name} contains {call}"


def test_agent_has_only_approved_tools():
    names = {tool["name"] for tool in tools}
    assert names == ALLOWED_TOOLS, f"Unexpected tools: {names - ALLOWED_TOOLS}"