#!/usr/bin/env python3
import os
import shutil
import subprocess
import sys


def find_ollama() -> str | None:
    found = shutil.which("ollama")
    if found:
        return found
    for candidate in (
        "/usr/local/bin/ollama",
        "/usr/bin/ollama",
        str(os.path.expanduser("~/.local/bin/ollama")),
    ):
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def ask_sneeble(prompt: str, model: str = "qwen2.5:1.5b"):
    if not prompt.strip():
        raise ValueError("Prompt cannot be empty.")

    ollama_bin = find_ollama()
    if not ollama_bin:
        print(
            "[sneeble 0W offline note] 'ollama' binary not found in Termux PATH; "
            "skipping external LLM call with zero background loops. "
            f"Prompt received: {prompt.strip()}"
        )
        return

    system_rule = (
        "You are sneeble, a concise local assistant in BANK_ONLY_NO_STOP_START mode. "
        "Do not invent financial balances, do not run background loops, and keep "
        "real AUD cash (A$20,000 total: A$7,000 bucket, A$13,000 buffer) and "
        "17-book tattoo catalog rules accurate."
    )
    full_prompt = f"System: {system_rule}\n\nUser: {prompt.strip()}"

    env = os.environ.copy()
    env["OLLAMA_KEEP_ALIVE"] = "0"

    proc = subprocess.run(
        [ollama_bin, "run", model, full_prompt],
        text=True,
        capture_output=True,
        env=env,
    )
    if proc.returncode != 0:
        print(f"Ollama exited with {proc.returncode}: {proc.stderr.strip()}", file=sys.stderr)
        sys.exit(proc.returncode)
    print(proc.stdout.strip())


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print('Usage: sneeble_agent.py "<prompt>" [model]')
        sys.exit(1)
    q = sys.argv[1]
    m = sys.argv[2] if len(sys.argv) > 2 else "qwen2.5:1.5b"
    ask_sneeble(q, m)
