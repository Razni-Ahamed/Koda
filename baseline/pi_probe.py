"""Exercise installed pi over loopback with a single permitted disposable-file read."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading

from runtime_probe import dump, request
from serve import MODEL, verify_model


def main():
    verify_model(request("/props"))
    marker = "calibration-record-73"
    package = Path(os.environ["APPDATA"]) / "npm/node_modules/@earendil-works/pi-coding-agent"
    record = {"client": json.loads((package / "package.json").read_text(encoding="utf-8"))["version"],
              "requests": []}

    class Proxy(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            if self.path != "/v1/chat/completions" or len(record["requests"]) >= 3:
                self.send_error(403)
                return
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            record["requests"].append({"tools": body.get("tools"), "roles": [m["role"] for m in body["messages"]],
                                      "tool_result_seen": any(m["role"] == "tool" and marker in str(m)
                                                               for m in body["messages"])})
            payload = {**body, "stream": False, "max_tokens": 160, "temperature": 0, "seed": 42,
                       "chat_template_kwargs": {"enable_thinking": False}}
            for k in ("stream_options", "max_completion_tokens", "store"):
                payload.pop(k, None)
            result = request("/v1/chat/completions", payload)
            choice = result["choices"][0]
            msg = choice["message"]
            delta = {"role": "assistant", "content": msg.get("content") or ""}
            calls = msg.get("tool_calls") or []
            if calls:
                if len(calls) != 1 or calls[0]["function"]["name"] != "read":
                    self.send_error(403, "Unexpected tool")
                    return
                params = json.loads(calls[0]["function"]["arguments"])
                if params.get("path") != "probe.txt" or set(params) - {"path", "offset", "limit"}:
                    self.send_error(403, "Unexpected path or argument")
                    return
                delta["tool_calls"] = [{"index": 0, **calls[0]}]
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for chunk, end in [(delta, None), ({}, choice["finish_reason"])]:
                event = {"id": result["id"], "model": body["model"], "created": result["created"],
                         "object": "chat.completion.chunk",
                         "choices": [{"index": 0, "delta": chunk, "finish_reason": end}]}
                self.wfile.write(("data: " + json.dumps(event) + "\n\n").encode())
            self.wfile.write(b"data: [DONE]\n\n")

    with tempfile.TemporaryDirectory() as folder, ThreadingHTTPServer(("127.0.0.1", 0), Proxy) as proxy:
        path = Path(folder)
        work = path / "workspace"
        work.mkdir()
        (work / "probe.txt").write_text(marker, encoding="utf-8")
        config = path / "config"
        config.mkdir()
        env = os.environ.copy()
        env.update(PI_OFFLINE="1", PI_TELEMETRY="0", PI_CODING_AGENT_DIR=str(config))
        provider = {"baseUrl": f"http://127.0.0.1:{proxy.server_port}/v1", "api": "openai-completions",
                    "apiKey": "local", "compat": {"supportsDeveloperRole": False, "supportsReasoningEffort": False},
                    "models": [{"id": MODEL, "contextWindow": 16384, "maxTokens": 512}]}
        (config / "models.json").write_text(json.dumps({"providers": {"local-probe": provider}}), encoding="utf-8")
        thread = threading.Thread(target=proxy.serve_forever, daemon=True)
        thread.start()
        try:
            result = subprocess.run(["node", str(package / "dist/bundle/cli.js"), "--provider", "local-probe",
                "--model", MODEL, "--no-context-files", "--no-session", "--no-extensions", "--no-skills",
                "--no-prompt-templates", "--no-themes", "--tools", "read", "--system-prompt",
                "Read the requested file, then answer with the exact contents.", "-p",
                "Use read exactly once on the relative path probe.txt and return its content."], cwd=work, env=env,
                timeout=50, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="replace")
            record.update(exit_code=result.returncode, stdout=result.stdout[-700:], stderr=result.stderr[-700:])
            record["passed"] = (result.returncode == 0 and marker in result.stdout and
                                any(r["tool_result_seen"] for r in record["requests"]))
            dump("pi-contract.json", record)
            print("pi contract", record["passed"], record["exit_code"], len(record["requests"]))
            if not record["passed"]:
                raise SystemExit(1)
        finally:
            proxy.shutdown()


if __name__ == "__main__":
    main()
