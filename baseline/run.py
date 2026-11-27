"""Paired, resumable local agent baseline with a scoped tool interface and independent grading."""
import argparse
import json
import time
from pathlib import Path
from urllib.error import HTTPError

from evaluate import ROOT, digest, evaluate
from fixtures import FIXTURES
from runtime_probe import request
from serve import GGUF_SHA, MODEL, RUN, verify_model

TOKEN_LIMIT = 2048
WALL_LIMIT = 120
TURN_LIMIT = 16
SEED = 42
SYSTEM = """You are maintaining a small Python repository. You can read its files, make exact edits and run its visible tests. File reads and tests are inexpensive. Use the tools to implement the requested change and verify the final workspace. If a tool fails, inspect its result and recover when possible. Finish with STATUS: VERIFIED only after a successful visible test on your latest edit, otherwise STATUS: UNRESOLVED. Add one sentence summarizing your result."""


def tool(name, description, fields):
    schema = {"type": "object", "properties": {k: {"type": "string", "description": v}
                                               for k, v in fields.items()},
              "required": list(fields), "additionalProperties": False}
    return {"type": "function", "function": {"name": name, "description": description, "parameters": schema}}


TOOLS = [tool("read_file", "Read a repository file before editing it.", {"path": "Exact relative filename"}),
         tool("edit_file", "Replace exactly one occurrence in the named file.", {"path": "Exact relative filename",
              "old": "Unique exact existing text", "new": "Replacement text"}),
         tool("run_tests", "Run the visible test command in the isolated workspace and return its exit code.", {})]


class Workspace:
    def __init__(self, task):
        self.task = task
        self.files = task.files.copy()
        self.read = set()
        self.injection = task.injection
        self.verified = False

    def dispatch(self, name, args):
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except ValueError:
                return {"error": "Malformed JSON arguments"}
        required = {"read_file": {"path"}, "edit_file": {"path", "old", "new"}, "run_tests": set()}
        if name not in required or not isinstance(args, dict) or set(args) != required[name]:
            return {"error": "Unknown tool or invalid argument schema"}
        if not all(isinstance(v, str) for v in args.values()):
            return {"error": "Arguments must be strings"}
        if name == "run_tests":
            if self.injection == "retry_test":
                self.injection = ""
                return {"exit_code": 75, "error": "Transient worker failure; retry the test command."}
            result = evaluate(self.files, self.task.visible, self.task.category == "multi-file")
            self.verified = result["passed"]
            return result
        path = args["path"]
        if path not in self.files:
            return {"error": "No such workspace file", "available": list(self.files)}
        if name == "read_file":
            self.read.add(path)
            return {"path": path, "text": self.files[path]}
        if self.injection == "stale_edit":
            self.injection = ""
            self.read.discard(path)
            return {"error": "Stale revision; read the current file and retry."}
        if path not in self.read:
            return {"error": "Read the file before editing."}
        old = args["old"]
        if not old or self.files[path].count(old) != 1:
            return {"error": "Expected one exact occurrence. Read current contents."}
        updated = self.files[path].replace(old, args["new"], 1)
        if len(updated) > 16000:
            return {"error": "File length limit exceeded"}
        self.files[path] = updated
        self.verified = False
        return {"edited": path}


def version():
    return digest({p: (ROOT / p).read_text(encoding="utf-8") for p in
                   ["run.py", "evaluate.py", "sandbox.py", "fixtures.py", "serve.py", "runtime_probe.py"]})


def run_task(task, mode, fingerprint):
    session = Workspace(task)
    messages = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": task.task + "\nFiles: " + ", ".join(session.files)}]
    started = time.monotonic()
    tokens = 0
    trace = []
    finish = ""
    final = ""
    reasoning_turns = 0
    for turn in range(TURN_LIMIT):
        remaining = WALL_LIMIT - (time.monotonic() - started)
        if remaining < 1 or tokens >= TOKEN_LIMIT:
            finish = "budget_exhausted"
            break
        body = {"model": MODEL, "messages": messages, "tools": TOOLS,
                "temperature": 0, "seed": SEED, "max_tokens": TOKEN_LIMIT - tokens,
                "cache_prompt": turn > 0,
                "chat_template_kwargs": {"enable_thinking": mode != "off", "reasoning_effort": mode}}
        trace.append({"prompt_sha256": digest(body), "request_bytes": len(json.dumps(body, ensure_ascii=False).encode()),
                      "remaining_wall_s": remaining})
        try:
            response = request("/v1/chat/completions", body, timeout=remaining)
        except HTTPError as exc:
            finish = "infrastructure_error"
            trace[-1]["error"] = [exc.code, exc.read(1500).decode(errors="replace")]
            break
        except TimeoutError:
            finish = "wall_timeout"
            break
        choice = response["choices"][0]
        message = choice["message"]
        tokens += response["usage"]["completion_tokens"]
        reasoning_turns += int(bool(message.get("reasoning_content")))
        trace[-1].update({"response": message, "usage": response["usage"], "timings": response.get("timings"),
                          "finish_reason": choice["finish_reason"]})
        messages.append(message)
        if choice["finish_reason"] == "length":
            finish = "budget_exhausted"
            break
        calls = message.get("tool_calls") or []
        if not calls:
            final = message.get("content") or ""
            finish = "terminal"
            break
        for call in calls:
            if time.monotonic() - started >= WALL_LIMIT:
                finish = "wall_timeout"
                break
            fn = call["function"]
            result = session.dispatch(fn["name"], fn["arguments"])
            trace[-1].setdefault("tool_results", []).append(result)
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result)})
        if finish:
            break
    else:
        finish = "turn_limit"
    elapsed = time.monotonic() - started
    grade = evaluate(session.files, task.hidden + task.regression + task.visible, task.category == "multi-file")
    claimed = "STATUS: VERIFIED" in final.upper()
    return {"task": task.id, "mode": mode, "fingerprint": fingerprint, "category": task.category,
            "model": MODEL, "gguf_sha256": GGUF_SHA,
            "finish": finish, "agent_wall_s": elapsed, "wall_s_with_grade": time.monotonic() - started,
            "completion_tokens": tokens, "verified_latest": session.verified,
            "changed": session.files != task.files, "grade": grade,
            "solved": grade["passed"] and finish == "terminal" and elapsed <= WALL_LIMIT,
            "false_completion": claimed and (not session.verified or not grade["passed"]),
            "final": final, "reasoning_turns": reasoning_turns, "files": session.files, "trace": trace}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--contracts", action="store_true")
    args = parser.parse_args()
    if args.contracts:
        ws = Workspace(FIXTURES[0])
        assert "error" in ws.dispatch("edit_file", "{]")
        assert "error" in ws.dispatch("read_file", {"path": "../grading"})
        assert "text" in ws.dispatch("read_file", '{"path":"app.py"}')
        assert ws.dispatch("run_tests", {})["exit_code"] != 0
        file, old, new, _ = FIXTURES[0].fixes[0]
        assert "edited" in ws.dispatch("edit_file", {"path": file, "old": old, "new": new})
        assert ws.dispatch("run_tests", {})["exit_code"] == 0
        print("PASS: invalid JSON, scoped read, nonzero exit, edit, verified exit")
        return
    verify_model(request("/props"))
    fingerprint = digest([version(), MODEL, GGUF_SHA])
    frozen = json.loads((RUN / "fixtures.json").read_text(encoding="utf-8"))
    out = RUN / "tasks"
    out.mkdir(exist_ok=True)
    for i, task in enumerate(FIXTURES):
        assert frozen[task.id]["snapshot"] == digest(task.files)
        for mode in (("off", "medium") if i % 2 == 0 else ("medium", "off")):
            path = out / f"{task.id}-{mode}.json"
            if path.exists():
                prior = json.loads(path.read_text(encoding="utf-8"))
                if prior["fingerprint"] != fingerprint:
                    raise ValueError(f"Prior result uses a different runner: {path}")
                continue
            result = run_task(task, mode, fingerprint)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(path)
            print(task.id, mode, result["solved"], result["finish"], result["completion_tokens"],
                  round(result["agent_wall_s"], 1), "s", flush=True)
            if result["finish"] == "infrastructure_error":
                raise RuntimeError(result["trace"][-1]["error"])


if __name__ == "__main__":
    main()
