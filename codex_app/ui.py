"""Small terminal UI primitives shared by the command-line entry point."""

import queue
import threading


GREY, CYAN, YELLOW, RED, GREEN, RESET = (
    "\033[90m", "\033[36m", "\033[33m", "\033[31m", "\033[32m", "\033[0m"
)


def colour_diff(diff: str, limit: int = 80) -> str:
    """Colour a unified diff for terminal output, truncating long output."""
    lines = diff.rstrip("\n").splitlines()
    out = []
    for line in lines[:limit]:
        if line.startswith(("+++", "---", "diff ", "index ")):
            out.append(f"{GREY}{line}{RESET}")
        elif line.startswith("@@"):
            out.append(f"{CYAN}{line}{RESET}")
        elif line.startswith("+"):
            out.append(f"{GREEN}{line}{RESET}")
        elif line.startswith("-"):
            out.append(f"{RED}{line}{RESET}")
        else:
            out.append(line)
    if len(lines) > limit:
        out.append(f"{GREY}... {len(lines) - limit} more lines (/diff shows them all){RESET}")
    return "\n".join(out)


class Screen:
    """Print what the agents are doing without interleaving team output."""

    def __init__(self):
        self.streaming_from = None
        self.lock = threading.RLock()

    def finish(self):
        with self.lock:
            if self.streaming_from:
                print()
                self.streaming_from = None

    def event(self, agent: str, kind: str, text: str) -> None:
        with self.lock:
            self._event(agent, kind, text)

    def _event(self, agent: str, kind: str, text: str) -> None:
        if kind == "answer":
            return
        if kind == "text":
            if self.streaming_from != agent:
                self.finish()
                print(f"\n{CYAN}[{agent}]{RESET} ", end="")
                self.streaming_from = agent
            print(text, end="", flush=True)
            return
        self.finish()
        if kind == "thinking":
            print(f"{GREY}  ({agent} thinking: {text.strip()[:160]}){RESET}")
        elif kind == "tool":
            print(f"{YELLOW}  > {agent}: {text}{RESET}")
        elif kind == "tool_result":
            print(f"{GREY}    {text[:160]}{RESET}")
        elif kind == "tool_error":
            print(f"{RED}    {text[:200]}{RESET}")
        elif kind == "plan":
            print(f"{CYAN}  {agent}'s plan:{RESET}")
            for line in text.splitlines():
                print(f"{CYAN}    {line}{RESET}")
        elif kind == "diff":
            print(f"{GREY}  {agent} changed:{RESET}\n{colour_diff(text)}")
        elif kind == "notice":
            print(f"{GREEN}* {text}{RESET}")

    def ask(self, question: str) -> str:
        self.finish()
        return input(f"{YELLOW}{question}{RESET}")


class InputPump:
    """Read terminal lines in a background thread while Codex is working."""

    def __init__(self, app, read=None):
        self.app, self.read = app, read or (lambda: input())
        self.lines: queue.Queue = queue.Queue()
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        while True:
            try:
                line = self.read()
            except (EOFError, KeyboardInterrupt, OSError, ValueError):
                self.lines.put(None)
                return
            if not self.app.take_line(line):
                self.lines.put(line)

    def get(self, prompt: str = ""):
        """Return the next line, or ``None`` when input has ended."""
        if prompt:
            print(prompt, end="", flush=True)
        while True:
            try:
                return self.lines.get(timeout=0.2)
            except queue.Empty:
                continue
