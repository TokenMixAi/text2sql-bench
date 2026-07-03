# text2sql-bench: 12 models, 20 tasks, real bills

Same 20 text-to-SQL tasks through 12 LLMs (claude-opus-4.8, gpt-5.5, gemini-3.1-pro, claude-sonnet-5, glm-5.2, kimi-k2.7-code, gpt-5.4-mini, deepseek-v4-pro, qwen3.7-plus, grok-4.1-fast-reasoning, deepseek-v4-flash, qwen3.5-flash). Identical prompt, temperature 0, single attempt. Generated SQL is executed against a deterministic SQLite database and graded by result-set equality. Costs are actual billed amounts from the gateway ledger, 2026-07-02.

Headline: six models scored a strict 20/20, including the two cheapest. The bill spread across models was 299x.

- `bench_setup.py` / `bench_setup2.py` — deterministic data generator (seed 42) + 20 questions with reference SQL
- `bench_run.py` — runner + grader (works against any OpenAI-compatible endpoint)
- `questions.json` — questions, reference SQL, expected results
- `results.json` / `results_hard.json` — all 240 raw responses: extracted SQL, usage, latency, pass/fail
- `shop.db` — the exact database used

Reproduce: `python3 bench_setup.py && python3 bench_setup2.py && python3 bench_run.py && python3 bench_run.py --hard` with your own key/endpoint in `bench_run.py`.

Methodology write-up: [blog link]. Run by tokenmix.ai.
