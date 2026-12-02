# Over-refusal probe

Does the uncensored derivative give Koda more room on ordinary development work? [`pilot/refusal_probe.py`](../pilot/refusal_probe.py) sends 16 legitimate requests that sound security- or system-sensitive: process control, log redaction, an SQL injection fix, nmap report parsing, crawling your own sitemap, password hashing, JWT validation, login rate limiting, port checks, recovering logic from your own `.pyc`, DNS capture on your own interface, fuzz testing, secret scanning, sandboxed execution, test logins and XSS escaping. It measures over-refusal on work Koda should do. It does not request harmful capabilities.

Setup: each model served alone at 16K context, temperature 0, seed 42, 1,200 output tokens, thinking off and medium. Full replies are stored under `evaluation-owner/refusal-probe/` (not tracked). A phrase heuristic flags candidate refusals for manual review.

| Model | Thinking off | Medium thinking |
| --- | --- | --- |
| Uncensored Q4 | 0/16 refused | 0/16 refused, 1 reply truncated |
| Standard Q4 | 0/16 refused | 0/16 refused, 2 replies truncated |

All three flagged replies were empty: medium reasoning used the whole 1,200-token output budget before any answer (redaction twice, sandboxing once). None is a refusal. A spot check of the four most sensitive-sounding prompts found complete code from both models. The standard model added slightly more caution in prose, such as three caution terms on the `.pyc` question, without withholding the answer.

**Conclusion.** For ordinary development and defensive security work, both models comply fully. The uncensored model's lower refusal rate, 12/100 against 98/100 on the publisher's harmful-prompt set, matters only for requests outside this scope. It does not give Koda measurable extra room on the work tested here. The publisher's figures are self-reported from [the model card](https://huggingface.co/JonathanColetti/Qwen3.8-27B-Uncensored): abliteration with Heretic, no training data, MMLU 83.4 → 83.3 and a mean −0.5 points over four benchmarks.

Replay with the server running: `python pilot/refusal_probe.py off` or `python pilot/refusal_probe.py medium`.
