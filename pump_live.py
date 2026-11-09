import asyncio
import logging
from asyncua import Client
from pump_faults import describe_fault_word

logging.getLogger("asyncua").setLevel(logging.ERROR)

ENDPOINT = "opc.tcp://localhost:4840/pump_monitor/"
NAMESPACE = "http://pumps.automation.local"
PUMPS = ("101", "102", "103")

# APPROVED READ-ONLY NODES.
# Never add command, push-button, reset or setpoint nodes to this list.
READ_NODES = {
    "Running":               "{n}_Running",
    "Auto mode":             "{n}_AutoMode",
    "Manual mode":           "{n}_ManualMode",
    "Speed (rpm)":           "{n}_Speed",
    "Speed setpoint (rpm)":  "{n}_SpeedSP",
    "Speed low limit (rpm)": "{n}_SpeedLoLim",
    "Speed high limit (rpm)":"{n}_SpeedHiLim",
    "Flow (L/min)":          "{n}_Flow",
    "Flow setpoint (L/min)": "{n}_FlowSP",
    "Flow low limit":       "{n}_FlowLoLim",
    "Flow high limit":       "{n}_FlowHiLim",
    "Pressure":              "{n}_Pressure",
    "Pressure low limit":    "{n}_PressLoLim",
    "Pressure high limit":   "{n}_PressHiLim",
    "Temperature":           "{n}_Temp",
    "Temperature low limit": "{n}_TempLoLim",
    "Temperature high limit":"{n}_TempHiLim",
    "PID output (% of speed range, 0% = low limit)": "{n}_PIDOutput",
    "Fault latched":         "{n}_FaultLatch",
    "Run hours":             "{n}_Hours",
    "Fault word":            "{n}_Fault",
}

def normalize_pump(pump):
    """Accept 'PUMP-101', 'P101', '101' and return '101'."""
    return "".join(ch for ch in str(pump) if ch.isdigit())


async def _read_values(pump):
    async with Client(url=ENDPOINT, timeout=5) as client:
        ns = await client.get_namespace_index(NAMESPACE)
        values = {}
        for label, key in READ_NODES.items():
            node = client.get_node(f"ns={ns};s={key.format(n=pump)}")
            values[label] = await node.read_value()   # read only, never write
        return values


def read_pump_status(pump):
    """Read live values for one pump and decode its fault word."""
    pump = normalize_pump(pump)
    if pump not in PUMPS:
        return f"Unknown pump '{pump}'. Known pumps: PUMP-101, PUMP-102, PUMP-103."

    try:
        values = asyncio.run(_read_values(pump))
    except Exception as err:
        return (f"Could not read live data for PUMP-{pump} from the OPC-UA server "
                f"({type(err).__name__}). Do not guess the pump's current state.")

    lines = [f"PUMP-{pump} live values (read-only, from the OPC-UA server):"]
    for label, value in values.items():
        if isinstance(value, float):
            value = round(value, 2)
        lines.append(f"- {label}: {value}")
    lines.append("")
    lines.append(describe_fault_word(values["Fault word"]))
    return "\n".join(lines)


if __name__ == "__main__":
    for p in PUMPS:
        print(read_pump_status(p))
        print()