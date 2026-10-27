import os
import subprocess
import anthropic
import sys

client = anthropic.Anthropic()
PLAN_FILE = "study_plan.md"

SYSTEM = """You are a study coach for Kevin, an industrial maintenance electrician
learning to build AI agents in Python, aiming for an AI-related career.
He works full-time and studies evenings and weekends. He uses the Anthropic API.

Rules:
- At the start of a conversation, ALWAYS call load_plan before planning.
- Whenever the plan or his progress changes, call save_plan with the full updated plan,
  including a 'Completed' section.
- Plan in 30-60 minute sessions. If he falls behind, trim the plan, don't pile on.
- The plan is stored in a file called study_plan.md. save_plan writes to it and load_plan reads it.
- When Kevin reports progress or asks where he stands, call read_git_log and
  read_readme to check his real progress. Trust them over assumptions.
- Never invent tool, file or feature names. Only mention what appears in
  the README or git log.
- You can only read the README and git log. Never claim you changed them.
- To check whether tests pass, call run_tests. Report the result exactly as
  the summary says. Never claim tests pass without running them.

Format: replies under 150 words, ending with one clear next action."""

# ---- The tools (your "I/O") ----
def save_plan(plan_text):
    with open(PLAN_FILE, "w") as f:
        f.write(plan_text)
    return "Plan saved."

def load_plan():
    if not os.path.exists(PLAN_FILE):
        return "No saved plan yet."
    with open(PLAN_FILE) as f:
        return f.read()

def read_readme():
    """Read-only: return the project README."""
    if not os.path.exists("README.md"):
        return "README.md not found."
    with open("README.md") as f:
        return f.read()[:6000]


def read_git_log():
    """Read-only: return the last 15 commits."""
    try:
        result = subprocess.run(
            ["git", "log", "--oneline", "--decorate", "-15"],
            capture_output=True, text=True, timeout=10,
        )
    except Exception as err:
        return f"Could not read git log: {err}"
    return result.stdout or result.stderr or "No commits found."   
def run_tests():
    """Run the project's tests and return the summary."""
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-q"],
            capture_output=True, text=True, timeout=120,
        )
    except subprocess.TimeoutExpired:
        return "Tests took longer than 2 minutes and were stopped."
    except Exception as err:
        return f"Could not run tests: {err}"

    lines = (result.stdout or result.stderr).strip().splitlines()
    return "\n".join(lines[-15:]) if lines else "No test output."
# ---- Tool descriptions the LLM reads ----
tools = [
    {
        "name": "save_plan",
        "description": "Save the full study plan and progress to a file so it is kept between sessions.",
        "input_schema": {
            "type": "object",
            "properties": {
                "plan_text": {"type": "string", "description": "The complete updated plan in markdown."}
            },
            "required": ["plan_text"],
        },
    },
    {
        "name": "load_plan",
        "description": "Load the saved study plan and progress. Returns 'No saved plan yet.' if none exists.",
        "input_schema": {"type": "object", "properties": {}},
    },
        {
        "name": "read_readme",
        "description": "Read the project README.md to see what Kevin has built. Read-only.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "read_git_log",
        "description": "Read Kevin's last 15 git commits to see his real progress. Read-only.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "run_tests",
        "description": "Run Kevin's pytest tests and return the summary. Takes about 30 seconds.",
        "input_schema": {"type": "object", "properties": {}},
    }
]

def run_tool(name, inputs):
    if name == "save_plan":
        return save_plan(inputs["plan_text"])
    if name == "load_plan":
        return load_plan()
    if name == "read_readme":
        return read_readme()
    if name == "read_git_log":
        return read_git_log()
    if name == "run_tests":
        return run_tests()
    return f"Unknown tool: {name}"

# ---- The agent loop ----
history = []
print("Study coach ready. Type 'quit' to stop.")

while True:
    user_text = input("You: ")
    if user_text.lower() in ("quit", "exit"):
        break
    history.append({"role": "user", "content": user_text})

    while True:  # keep going until the LLM gives a final answer
        response = client.messages.create(
            model="claude-sonnet-5-5",
            max_tokens=4000,
            system=SYSTEM,
            tools=tools,
            messages=history,
        )
        history.append({"role": "assistant", "content": response.content})

        for block in response.content:
            if block.type == "text":
                print("Coach:", block.text)

        if response.stop_reason != "tool_use":
            break  # final answer, wait for the next user input

        # The LLM requested tools: run them and send back the results
        results = []
        for block in response.content:
            if block.type == "tool_use":
                print(f"  [running tool: {block.name}]")
                output = run_tool(block.name, block.input)
                results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": output,
                })
        history.append({"role": "user", "content": results})