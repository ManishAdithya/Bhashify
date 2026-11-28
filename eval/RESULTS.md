# Evaluation results

All numbers below come from saved runs of [`run_eval.py`](run_eval.py) and [`compare_strategies.py`](compare_strategies.py). Everything was measured on the **held-out test split** of the [Telglish dataset](../data/README.md), which the app never sees.

**Setup:** GPT-OSS-120B on Groq, reasoning effort "low", temperature 0.3. Translations are graded by a **different** model (Qwen 3.8 27B) as the judge. "Correct" means a judge score of 4 or 5 out of 5 (meaning preserved).

> **Caveat:** the test sentences were drafted with an LLM and reviewed by a native speaker. LLM-written text is cleaner than real chat, so treat these scores as an **upper bound** on real-world accuracy.

## 1. Translation: 140 test sentences

| | Without retrieval | With retrieval (4 similar examples) |
|---|---|---|
| **Correct meaning** (judge ≥ 4) | **73.6%** (103/140) | **73.6%** (103/140) |
| Average judge score (1–5) | 4.04 | 4.01 |
| chrF (0–100) | 69.0 | 70.4 |
| Average response time | 0.61 s | 0.67 s |

**Retrieval was neutral overall.** It fixed 6 sentences and broke 6. It helped dialect and slang categories and slightly hurt some plain ones. With 140 sentences, a swing of ±6 is within run-to-run noise, since the model isn't deterministic. It stays on because of the dialect gains and its negligible cost (<1 ms search, +0.06 s).

### By category (average judge score, 7 sentences each)

| Category | Without retrieval | With retrieval |
|---|---|---|
| Telugu script | 5.00 | 5.00 |
| Phone / tech | 4.71 | 4.86 |
| Office / work | 4.71 | 4.71 |
| Short messages | 4.43 | 4.71 |
| Long, messy messages | 4.71 | 4.43 |
| Movies / cricket | 4.57 | 4.29 |
| Payments / banking | 4.43 | 4.29 |
| Polite requests | 4.86 | 4.29 |
| Family | 4.29 | 4.14 |
| Travel | 4.29 | 4.14 |
| Food / restaurants | 4.29 | 4.00 |
| Shopping / delivery | 4.29 | 3.86 |
| Rayalaseema dialect | 3.14 | **3.86** |
| Friends' slang | 3.43 | **3.86** |
| Emotions | 4.00 | 3.71 |
| College / exams | 3.86 | 3.71 |
| Health | 3.29 | 3.57 |
| Daily chat | 3.00 | 3.00 |
| Telangana dialect | 3.00 | 3.00 |
| Andhra dialect | 2.57 | 2.86 |

Telugu **script** is translated perfectly. **Dialects and everyday chat** are the weakest areas.

## 2. Error analysis: why 37 sentences fail

Most failures are **basic everyday verbs** the model doesn't know in romanized form, not slang or grammar:

| Telglish | Means | Model said |
|---|---|---|
| nenu inka nidra **lechaledu** | I haven't **woken up** yet | "I still haven't fallen asleep" |
| dinner ki em **vandutunnav**? | What are you **cooking** for dinner? | "What are you bringing for dinner?" |
| repu tondaraga **leputava**? | Will you **wake me** up early tomorrow? | "Will you leave early tomorrow?" |
| lab record inka rayaledu, sir **tidtaru** | …sir will **scold** me | "…the professor will provide it" |
| hostel food **tinaleka chastunna** | I **can't stand** the hostel food | "I'm eating the hostel food" |
| **akka intiki** vellali ee sunday | I have to go to my **elder sister's house** | "Sister, you should go home" |

Retrieval can't fix these because the example pool doesn't contain the words. That points to a **knowledge gap in the model**, not a prompting problem.

## 3. Strategy experiment

Each strategy was re-run on the failing sentences and graded by the same judge. The run was split over two days by Groq's free-tier daily token limit.

**Round 1: four strategies on the first 20 failing sentences**

| Strategy | Fixed (of 20) | Net of luck* | Cost |
|---|---|---|---|
| Re-run current setup | 2 | (baseline) | — |
| Script hint: rewrite in Telugu script in hidden reasoning | 3 | +1 | none |
| Reasoning effort "medium" | 6 | +4 | slower |
| **Two-step pivot:** convert to Telugu script, then translate with it | **8** | **+6** | 2 calls in a row |

\*Re-running the same setup fixed 2 sentences by chance, so each strategy's real gain is its count minus 2.

**Round 2: the pivot (the round-1 winner) on the other 17 failing sentences, plus a regression check on 10 currently-correct ones**

| | Pivot | Re-run current setup |
|---|---|---|
| Failing sentences fixed | 5 / 17 | (not re-run, to save quota) |
| Correct sentences kept correct | **10 / 10** | 10 / 10 |

**Combined: the pivot fixed 13 of the 37 failing sentences and broke none of the 10 checked.** Subtracting the ~10% luck rate from round 1 (about 4 sentences), that's roughly **+9 sentences, an estimated ~80% correct overall** (from 73.6%). That estimate was checked with a full run (below).

**What no strategy fixed: dialect vocabulary.** In round 2, all 5 Andhra sentences, 3 of 4 Telangana and both Rayalaseema sentences stayed wrong (`aadu… ethatledu`, `sanchi pattuko`, `kodi pandelu`, `yerugudu`). The model doesn't know these words in any script, so prompting can't help. A model with more Telugu knowledge, or fine-tuning, could.

**Trade-off:** the pivot makes two model calls one after the other. The answer starts streaming only after the Telugu-script step, and each translation uses about twice the tokens. Measured times in this experiment are inflated by rate-limit waits, so they aren't reported.

**Decision:** the pivot is now **on by default in Translate mode** (`app/pipeline.py`, switch off with `TRANSLATE_PIVOT=0`). The full run below confirms a smaller gain than estimated.

### Full 140-sentence confirmation run

All 140 test sentences, with the pivot and retrieval on (the app's default), graded by the same judge. The run was split over two days by the daily token limit, using `--checkpoint` to resume.

| | Direct (with retrieval) | **Pivot** (with retrieval) |
|---|---|---|
| **Correct meaning** (judge ≥ 4) | 73.6% (103/140) | **77.1%** (108/140) |
| Average judge score (1–5) | 4.01 | 4.14 |
| chrF (0–100) | 70.4 | 71.5 |

**Net +5 sentences: 11 fixed, 6 broken.** That's less than the ~+9 estimated from the targeted experiment. The experiment only checked 10 correct sentences for breakage. On all 103, the pivot broke 6 (`col-06`, `off-02`, `mov-12`, `emo-06`, `long-04`, `long-10`), for mixed reasons: misread words (`reviews baaledu` → "there are no reviews", `godava` → "a mess" instead of "a fight"), a flipped request (`notes pampava?` → "Should I send the notes?"), and details added to longer messages ("but I'll manage", "today"). A ±5 swing is close to run-to-run noise (retrieval moved 6 sentences each way), so the honest summary is: **a small, likely real gain**, consistent with the targeted experiment's direction.

| Category | Direct | Pivot |
|---|---|---|
| Health | 3.57 | **4.14** |
| Shopping / delivery | 3.86 | **4.29** |
| Friends' slang | 3.86 | **4.29** |
| Daily chat | 3.00 | 3.29 |
| Telangana dialect | 3.00 | 3.29 |
| Andhra dialect | 2.86 | 3.00 |
| College / exams | 3.71 | **3.29** ↓ |
| Long, messy messages | 4.43 | **4.14** ↓ |

The rest moved by at most 0.3. Latency isn't reported, because rate-limit waits during the run inflated it.

*Note:* between rounds, a prompt-injection safety rule was added to the system prompt. It doesn't concern translation content, but the two rounds didn't use byte-identical prompts.

## 4. Validating the judge

An LLM judge is only useful if it agrees with a human. On a 10-sentence pilot, 5 translations were wrong according to the native-speaker reference.

| Judge | Caught the 5 wrong translations | Reported accuracy |
|---|---|---|
| Same model grading itself, lenient prompt | 2 of 5 | 80% |
| Same model, strict meaning-by-meaning prompt | 5 of 5 | 50% |
| **Different model (Qwen), strict prompt** (used above) | **5 of 5** | 50% |

The lenient self-graded judge overstated accuracy by 30 points. That's why the eval uses a strict prompt and a separate judge model. The strict prompt's examples were deliberately chosen to have nothing to do with the test sentences, so the judge isn't tuned to the test set.

## 5. Language detection and Telugu script (preliminary)

| | Result | Sample size |
|---|---|---|
| Telugu vs. not-Telugu detection | 13/13 correct | 10 Telugu + 3 non-Telugu |
| "Convert to Telugu script" mode (chrF vs. reference script) | 79.2 | 5 sentences from the public tenglish dataset |

These samples are too small to quote as final numbers. Full runs (158 detection rows, 50 Telugu-script pairs) are pending.

## How to reproduce

```bash
python -m eval.run_eval --judge --retrieval-k 0     # without retrieval
python -m eval.run_eval --judge                     # with retrieval (default k = 4)
python -m eval.run_eval --native 50                 # Telugu-script mode
python -m eval.compare_strategies eval/results/<run>.json
python -m eval.run_eval --judge --skip-detection --checkpoint eval/results/full.jsonl  # resumable
```

A full 140-sentence run with a judge uses roughly 200k tokens, about one day of Groq's free tier. With `--checkpoint`, a run stopped by the limit continues where it left off when started again.
