# 6. Evaluation: how do you know it's good?

"I tried 3 sentences and it looked fine" is not evaluation. Measuring quality is what separates an AI *engineer* from someone who made a demo. Script: `eval/run_eval.py`. Data: `data/telglish.jsonl`. Results: `eval/RESULTS.md`.

## 6.1 The dataset and the split

300 Telglish sentences across 20 topics and 3 dialects, each with an English reference:

```json
{"id": "tg-06", "text": "aadu ninna nunchi phone ethatledu", "reference": "He hasn't been picking up the phone since yesterday.",
 "category": "telangana", "dialect": "telangana", "split": "test", "status": "ok", "reviewed": true}
```

They're split into two parts that must never mix:
- **pool (160):** examples the app may show the model at runtime (retrieval)
- **test (140):** used *only* to measure accuracy

The split is **stratified**: each category is divided evenly, so both parts have the same mix of topics.

**Where the data came from:** the sentences were drafted with an LLM to cover many topics quickly, then reviewed one by one by a native speaker. Be upfront about this in interviews. LLM-written text is cleaner than real chat, so scores on it are an **upper bound**. Adding real messages makes the test harder and more honest.

## 6.2 Metric 1: accuracy (language detection)

`correct / total`: does the detector say "Telugu" for Telugu and "not Telugu" for Hindi, Tamil, Kannada, etc. (`data/negatives.jsonl`)?

- With small test sets, one mistake moves the number a lot (1 of 13 = 8 points). **Small test sets give noisy numbers.**
- Accuracy hides *which* cases fail. Always look at the failures, not just the number.

## 6.3 Metric 2: chrF (automatic translation score)

Compares the translation to the reference by counting overlapping **character n-grams**. Gives 0–100, higher = more similar. It's implemented from scratch in ~20 lines (`chrf()`).

- ✅ Cheap, instant, repeatable.
- ❌ **It punishes valid paraphrases.** "I want a refund" vs "I need my money back" share little text but mean the same.

Other metrics you'll hear about: **BLEU** (word n-grams, the classic), **COMET** (a neural model that judges meaning and correlates better with humans), **BERTScore**.

## 6.4 Metric 3: LLM-as-a-judge

Ask an LLM: "Here's the source, a reference and a candidate. Score the meaning from 1–5." "Correct" in this project means a score of 4 or 5.

- ✅ Understands paraphrases; scales to thousands of examples.
- ❌ **Judges have biases**: they reward fluent answers and tend to prefer their *own* outputs.

**What happened in this project (a great interview story):** the first judge was the same model that wrote the translations, with a lenient prompt. On a 10-sentence pilot it reported **80% correct**. Comparing by hand against the native-speaker references, only **50%** were actually right. It had given 5/5 to "I haven't **slept**" when the meaning was "I haven't **woken up**".

The fixes:
1. A **strict prompt** that compares meaning idea by idea (who did what, to whom, negation, tense).
2. A **different judge model** (Qwen grades GPT-OSS) to avoid self-preference bias.
3. **Validating the judge**: checking that it caught all 5 known errors before trusting it on 140 sentences.

## 6.5 Metric 4: human evaluation

The gold standard: native speakers check outputs. All 300 references in this dataset were reviewed by a native speaker, and the judge was validated against human judgment. Saying "I validated the judge against native-speaker labels" in an interview is strong.

## 6.6 Latency and cost are metrics too

The eval records response time. For a product, quality, **speed** and **cost** trade off against each other. On Groq's free tier, a full 140-sentence run with a judge uses about 200k tokens, which is a whole day's quota. That limit shaped how experiments were run.

## 6.7 Data leakage ⚠️

**Data leakage** means test information sneaks into what you build, so the score looks better than reality. It happened several times in this project, and each one was caught:

- Two test sentences were **copies of the detector's own prompt examples**. They were removed from the test set.
- The strict judge prompt was first written **using the failing test sentences as its examples**. It was rewritten with unrelated examples, and re-checked that it still catches the errors.
- The "think in Telugu script" hint was first written with **test-set words** (`nidra lechaledu`, then `nenu chudale`). It was replaced with a verb that appears nowhere in the data (`kadagaledhu`).

The safeguard is **automated**: `tests/test_data.py` fails if any test sentence appears in the example pool or in any prompt, and `tests/test_retrieval.py` fails if the retriever could ever return a test sentence.

Rules of thumb:
- Keep a **held-out** test set and never tune on it.
- When writing prompt examples, check they don't come from the test set.
- If you tune prompts by looking at test failures, your score becomes optimistic. Say so.

## 6.8 Measuring changes: before and after

The point of an eval is to compare versions. Two examples from this project:

| Change | Result | Lesson |
|---|---|---|
| Add retrieval of similar examples | 73.6% → 73.6% (6 fixed, 6 broken) | An idea that sounds great can be neutral. Measure, don't assume. |
| "Pivot": convert to Telugu script first, then translate | fixed 8 of 20 failures vs 2 by luck (targeted run); full run: 73.6% → 77.1% (11 fixed, 6 broken) | A targeted experiment overestimates: it barely checked for breakage. Confirm on the full set |

Note the **luck baseline**: re-running the *same* setup fixed 2 of 20 failures purely by chance, because the model isn't deterministic. Without that baseline, every strategy would look 2 points better than it is.

## 6.9 How to run

```bash
python -m eval.run_eval --judge                  # detection + translation, with judge
python -m eval.run_eval --judge --retrieval-k 0  # without retrieval, for comparison
python -m eval.run_eval --native 50              # + Telugu-script mode
python -m eval.run_eval --limit 20               # quick run
python -m eval.compare_strategies eval/results/<run>.json
```

Results are saved to `eval/results/*.json` so you can compare runs.

## 6.10 Exercises

1. Find an example in a results file where chrF is low but the judge gave 5. Why did chrF fail?
2. Add 20 real messages from your chats (anonymized!) with the review tool's "Add your own" tab, re-run, and compare the score on real vs drafted sentences.
3. Pick 10 judge scores and check them yourself. Do you agree? That's validating the judge.
