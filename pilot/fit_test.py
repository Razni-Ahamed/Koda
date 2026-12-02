"""Load the pinned base in 4-bit, attach LoRA and measure one training step at several real text lengths.

Measures fit only. It trains on repeated source code, saves nothing, and its adapter is discarded.
Usage: fit_test.py <model directory> <report.json> [length ...]
"""
import json
import math
import os
import resource
import sys
import threading
import time
from pathlib import Path

os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", WANDB_DISABLED="true")
from unsloth import FastModel  # noqa: E402  (must be imported before transformers)
import torch  # noqa: E402

SEED = 3407
GIB = 1024 ** 3
HOST_FLOOR = 3 * GIB  # do not start a longer step with less host memory than this


def meminfo():
    values = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        key, rest = line.split(":", 1)
        values[key] = int(rest.split()[0]) * 1024
    return values


class HostWatch(threading.Thread):
    """Records the lowest available memory and the highest swap use while running."""

    def __init__(self):
        super().__init__(daemon=True)
        self.low, self.swap, self.done = float("inf"), 0, threading.Event()

    def run(self):
        while not self.done.wait(0.5):
            info = meminfo()
            self.low = min(self.low, info["MemAvailable"])
            self.swap = max(self.swap, info["SwapTotal"] - info["SwapFree"])


def vram():
    return {"allocated_gib": round(torch.cuda.max_memory_allocated() / GIB, 2),
            "reserved_gib": round(torch.cuda.max_memory_reserved() / GIB, 2),
            "device_free_gib": round(torch.cuda.mem_get_info()[0] / GIB, 2)}


def main(model_dir, report_path, lengths):
    torch.manual_seed(SEED)
    report = {"model_dir": model_dir, "seed": SEED, "torch": torch.__version__, "steps": []}

    def save():
        Path(report_path).write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")

    watch = HostWatch()
    watch.start()
    started = time.perf_counter()
    model, tokenizer = FastModel.from_pretrained(
        model_name=model_dir, max_seq_length=max(lengths), load_in_4bit=True, full_finetuning=False,
        offload_embedding=True, dtype=torch.bfloat16, local_files_only=True, trust_remote_code=False,
        low_cpu_mem_usage=True)
    report["load"] = {"seconds": round(time.perf_counter() - started, 1), **vram(),
                      "host_low_available_gib": round(watch.low / GIB, 2), "swap_peak_gib": round(watch.swap / GIB, 2)}
    save()
    print("LOADED", report["load"], flush=True)
    tokenizer = getattr(tokenizer, "tokenizer", tokenizer)
    model = FastModel.get_peft_model(
        model, finetune_vision_layers=False, finetune_language_layers=True, finetune_attention_modules=True,
        finetune_mlp_modules=True, r=16, lora_alpha=16, lora_dropout=0, bias="none",
        use_gradient_checkpointing="unsloth", random_state=SEED)
    trainable = {n: p for n, p in model.named_parameters() if p.requires_grad}
    assert trainable and all("lora_" in n for n in trainable), "Only LoRA parameters may train"
    assert not any("visual" in n or "vision" in n for n in trainable), "Vision must stay frozen"
    report["lora"] = {"tensors": len(trainable), "parameters": sum(p.numel() for p in trainable.values())}
    optimizer = torch.optim.AdamW(trainable.values(), lr=1e-4)
    text = Path(__file__).read_text(encoding="utf-8") * 40
    ids = tokenizer(text, add_special_tokens=False)["input_ids"]
    assert len(ids) >= max(lengths)
    b_name = next(n for n in trainable if "lora_B" in n)
    for length in lengths:
        if meminfo()["MemAvailable"] < HOST_FLOOR:
            report["steps"].append({"tokens": length, "skipped": "available host memory is below the floor"})
            print("SKIPPED", length, flush=True)
            break
        watch.low = meminfo()["MemAvailable"]  # per-length minimum
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        before = trainable[b_name].detach().float().cpu().clone()
        entry = {"tokens": length}
        try:
            model.train()
            batch = torch.tensor([ids[:length]], device="cuda")
            torch.cuda.synchronize()
            started = time.perf_counter()
            loss = model(input_ids=batch, attention_mask=torch.ones_like(batch), labels=batch.clone()).loss
            loss.backward()
            norm = torch.nn.utils.clip_grad_norm_(trainable.values(), 1.0)
            optimizer.step()
            optimizer.zero_grad(set_to_none=True)
            torch.cuda.synchronize()
            entry.update(fits=True, seconds=round(time.perf_counter() - started, 2), loss=round(loss.item(), 4),
                         grad_norm=round(float(norm), 4), finite=math.isfinite(loss.item()) and math.isfinite(float(norm)),
                         lora_b_changed=not torch.equal(before, trainable[b_name].detach().float().cpu()), **vram())
        except torch.cuda.OutOfMemoryError as error:
            entry.update(fits=False, error=str(error)[:300], **vram())
        entry.update(host_low_available_gib=round(watch.low / GIB, 2), swap_peak_gib=round(watch.swap / GIB, 2))
        report["steps"].append(entry)
        save()
        print("STEP", entry, flush=True)
        if not entry["fits"]:
            break
    watch.done.set()
    report["process_peak_rss_gib"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024 / GIB, 2)
    save()
    print("FIT TEST DONE", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], [int(v) for v in sys.argv[3:]] or [512, 1024, 2048])
