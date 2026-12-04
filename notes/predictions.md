# Predictions

Prediction: there are 24 subscribers total, in 3 different groups, with 8 subscribers in each group.

---

Prompt: Write a subject-line check for an issue file, against `docs/email-rules.md` rule 1 ("Start with a line `Subject: ...` of 50 characters or fewer"). Here are my six cases and the answer I expect for each, fixed before any test or code exists — once the tests are written to match these, the answers don't change; if a test disagrees with the code later, the code is wrong, not this list.

Two judgment calls the rule itself doesn't spell out, so I'm stating them now rather than leaving them to guess later: the 50-character limit counts only the text after `Subject: `, not the prefix; and an empty subject fails even though 0 is "50 or fewer," because a subject with nothing in it isn't a subject.

1. No `Subject:` line at all — the file starts with `Preview: ...` instead → FAIL: "No Subject line found."
2. A `Subject:` line that exists but isn't the first line (something else, e.g. a blank line, comes before it) → FAIL: "Subject line must be the first line."
3. An empty subject — the line is exactly `Subject: ` with nothing after it → FAIL: "Subject line is empty."
4. A subject of exactly 50 characters — `Subject: Your tea box ships this Monday morning, Steep Club` → PASS.
5. A subject of exactly 51 characters — `Subject: Your tea box ships this Monday morning, Steep Club!` → FAIL: "Subject line is 51 characters (limit 50)."
6. A normal, clearly valid subject — `Subject: The Steep Club opens Monday` (27 characters) → PASS.

---

Prediction: with `--latency 0.3`, sending 24 emails one by one takes 24 × 0.3 = **7.2 seconds** — each wait happens after the one before it finishes, so the waits add up.

Sending 24 emails five at a time takes 5 rounds (5, 5, 5, 5, 4) × 0.3 = **1.5 seconds** — within a round the five waits happen together, so a round costs 0.3s no matter how many of the five are running, and only the number of rounds (⌈24 / 5⌉) adds up.

---

Prompt: Add `--latency <seconds>` to `mailroom send`, a wait before each request to the practice server that stands in for real network delay.

* First, send one by one (sequential). Time the whole run and print how long it took.
* Then, send at once, with a limit on how many run at the same time (a concurrency limit) — results still come back in subscriber order, not finish order.

Tests first. My predicted timings at `--latency 0.3`, 24 subscribers: one by one 7.2s; five at a time 1.5s.

Answer: `send_plan_sequential` and `send_plan_concurrent` are built and tested with a fake post/sleep — order-preservation and the "never more than 5 at once" cap are both proven by fast unit tests, no real waiting involved.

Run for real against this machine's practice server, the predicted timings didn't hold: sequential took 61s and five-at-a-time took 57s for 24 emails, not 7.2s/1.5s. Two separate causes: (1) this practice server itself answers slowly (~2s per request, independent of `--latency`), so the real total is far above the back-of-envelope math; (2) `send_plan_concurrent` makes the real HTTP call with a *blocking* `httpx.post`, so even though the semaphore correctly caps 5 slots, the real network calls still serialize on the one event-loop thread — only the artificial `--latency` sleep actually overlaps. Making the real call non-blocking too (`asyncio.to_thread` or `httpx.AsyncClient`) would fix the concurrent case, but I left it as is for now, by your choice.

---

