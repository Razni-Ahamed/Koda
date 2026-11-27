"""Filled chat-context smoke test with interleaved repository text and a real tool exchange."""
from runtime_probe import request, dump
from run import tool
from serve import MODEL, verify_model

TOOLS = [tool("lookup_profile", "Retrieve the active profile using its exact registry key.",
              {"key": "Value assigned to active_profile_key"})]


def main():
    verify_model(request("/props"))
    reports = []
    for window in (4096, 8192, 16384):
        needle = f"local-profile-{window * 41 + 7}"
        receipt = f"receipt-{window * 13 + 3}"
        def make(n):
            lines = [f"def component_{i}(x): return x * {i % 61 + 1} + {i % 769}"
                     for i in range(n)]
            lines.insert(n // 2, f"active_profile_key = '{needle}'")
            return [{"role": "system", "content": "Look up the active profile using the tool, then reply with the receipt alone."},
                    {"role": "user", "content": "Find the active_profile_key inside this generated code listing and use it.\n" + "\n".join(lines)}]
        kwargs = {"enable_thinking": False}
        def size(messages):
            prompt = request("/apply-template", {"messages": messages, "tools": TOOLS,
                                                 "chat_template_kwargs": kwargs})["prompt"]
            return len(request("/tokenize", {"content": prompt, "parse_special": True, "add_special": False})["tokens"])
        lo, hi = 0, window // 5
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if size(make(mid)) <= window - 256:
                lo = mid
            else:
                hi = mid
        messages = make(lo)
        body = {"model": MODEL, "messages": messages, "tools": TOOLS, "chat_template_kwargs": kwargs,
                "seed": 42, "temperature": 0, "max_tokens": 96, "cache_prompt": False}
        response = request("/v1/chat/completions", body)
        msg = response["choices"][0]["message"]
        calls = msg.get("tool_calls") or []
        import json
        correct = (len(calls) == 1 and calls[0]["function"]["name"] == "lookup_profile" and
                   json.loads(calls[0]["function"]["arguments"]) == {"key": needle})
        record = {"window": window, "lines": lo + 1, "first_usage": response["usage"], "correct_key": correct}
        if correct:
            messages.extend([msg, {"role": "tool", "tool_call_id": calls[0]["id"], "content": receipt}])
            result = request("/v1/chat/completions", {**body, "messages": messages, "cache_prompt": True})
            choice = result["choices"][0]
            record.update(final_usage=result["usage"], receipt_seen=choice["message"]["content"].strip() == receipt,
                          finish_reason=choice["finish_reason"])
        reports.append(record)
        dump("filled-chat.json", reports)
        print(record, flush=True)


if __name__ == "__main__":
    main()
