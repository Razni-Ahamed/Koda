"""Measure filled contexts and record the effective chat template and runtime."""
import hashlib
import json
import threading
import subprocess
import time
from urllib.request import Request, urlopen

from serve import RUN


def request(path, data=None, timeout=180):
    body = json.dumps(data, ensure_ascii=False).encode() if data is not None else None
    req = Request("http://127.0.0.1:18384" + path, data=body,
                  headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=timeout) as response:
        return json.load(response)


def dump(name, obj):
    path = RUN / name
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)


def collect_gpu(stop, readings):
    while not stop.is_set():
        raw = subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used,temperature.gpu,power.draw",
                                       "--format=csv,noheader,nounits"], text=True).strip()
        readings.append({"time": time.time(), "gpu": raw})
        stop.wait(0.5)


if __name__ == "__main__":
    props = request("/props")
    template = props.pop("chat_template")
    props["template_sha256"] = hashlib.sha256(template.encode()).hexdigest()
    props["gguf_sha256"] = "e00082f779fa385cee8c68a3ec8833a75778cc87272240b942f74e0b8243e520"
    props["slots"] = request("/slots")
    if props["model_alias"] != "standard-q4" or props["total_slots"] != 1:
        raise RuntimeError("Unexpected model or active slot configuration")
    for mode in ["off", "medium"]:
        args = {"enable_thinking": mode != "off", "reasoning_effort": mode}
        result = request("/apply-template", {"messages": [{"role": "user", "content": "What is 8 plus 7?"}],
                                             "chat_template_kwargs": args})
        props[mode + "_rendered"] = result
    dump("runtime.json", props)
    rows, readings = [], []
    stop = threading.Event()
    monitor = threading.Thread(target=collect_gpu, args=(stop, readings), daemon=True)
    monitor.start()
    try:
        for size in (4096, 8192, 16384):
            for policy, text in [("fresh", "job alpha code\n"), ("append", "job alpha code\n"),
                                 ("switch", "other tests now\n")]:
                unit = request("/tokenize", {"content": text, "add_special": False})["tokens"]
                # The append retains the previous whole prompt and adds eight prompt tokens.
                length = size - 96 + (8 if policy == "append" else 0)
                ids = (unit * (length // len(unit) + 1))[:length]
                start = time.monotonic()
                data = {"prompt": ids, "n_predict": 24, "ignore_eos": True, "temperature": 0,
                        "seed": 42, "cache_prompt": policy != "fresh", "stream": True}
                req = Request("http://127.0.0.1:18384/completion", data=json.dumps(data).encode(),
                              headers={"Content-Type": "application/json"})
                first = None
                with urlopen(req, timeout=180) as response:
                    for line in response:
                        if line.startswith(b"data: {"):
                            event = json.loads(line[6:])
                            if first is None and event.get("content"):
                                first = time.monotonic() - start
                            if event.get("stop"):
                                result = event
                rows.append({"window": size, "case": policy, "input_tokens": length,
                             "wall_s": time.monotonic() - start, "first_text_s": first,
                             "timings": result["timings"], "truncated": result.get("truncated"),
                             "cached": result.get("tokens_cached")})
                print(size, policy, rows[-1]["timings"], flush=True)
                dump("contexts.json", rows)
    finally:
        stop.set()
        monitor.join(timeout=3)
        dump("context-gpu.json", readings)
