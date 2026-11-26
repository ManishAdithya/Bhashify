# 6. Evaluation: how do you know it's good?

"I tried 3 sentences and it looked fine" is not evaluation. Measuring quality is what separates an AI *engineer* from someone who made a demo. Script: `eval/run_eval.py`, data: `eval/testset.jsonl`.

## 6.1 The test set

Each line is one labelled example:

```json
{"id": "te-01", "language": "Telugu", "input": "nenu ninna order chesanu ...", "reference": "I placed an order yesterday ..."}
```

- `language` is the **label** for detector accuracy.
- `reference` is a human translation to compare against.

Good test sets are **realistic** (real user-style messages), **diverse** (languages, lengths, topics, slang), and include **hard cases** on purpose. Ours has 25. Real projects use hundreds to thousands. Growing it is a valuable contribution in itself.

## 6.2 Metric 1: accuracy

`correct / total`. Our detector: 23/25 = 92%. Simple and clear, but:
- With 25 examples, one mistake = 4 percentage points. **Small test sets give noisy numbers.**
- Accuracy hides *which* classes fail. A **confusion matrix** (rows = true language, columns = predicted) shows e.g. "Kannada often confused with Tamil". Exercise: print one.

## 6.3 Metric 2: chrF (automatic translation score)

Compares our translation to the reference by counting overlapping **character n-grams** (sequences of 1–6 characters). Gives 0–100, higher = more similar. We implemented it from scratch in ~20 lines (`chrf()`). Read it!

- ✅ Cheap, instant, repeatable. Good for comparing *versions* of your prompt or *different models*.
- ❌ Two perfect translations can differ in wording: "I want a refund" vs "I need my money back" share little text but mean the same. **chrF punishes valid paraphrases.**

Other metrics you'll hear about: **BLEU** (word n-grams, older, the classic), **COMET** (a neural model that judges meaning and correlates better with humans), **BERTScore**.

## 6.4 Metric 3: LLM-as-a-judge

Ask a (preferably strong) LLM: "Here's the source, a reference and a candidate. Score meaning from 1–5." (`JUDGE_PROMPT` in the script.)

- ✅ Understands paraphrases and meaning; scales to thousands of examples.
- ❌ Judges have biases: they prefer longer answers and often prefer their *own* outputs. Using the same model to generate and judge is convenient but not ideal. A stronger or different judge model is better. Spot-check the judge against your own opinion.

## 6.5 Metric 4: human evaluation

The gold standard: native speakers rate outputs. Slow and expensive, but you should do a small amount of it (ask Telugu-, Hindi- and Tamil-speaking friends to rate 20 outputs each). Saying "I validated with native speakers" in an interview is strong.

## 6.6 Latency and cost are metrics too

The eval prints average latency. For a product: quality, **speed** (TTFT, total time) and **cost** (tokens × price) trade off against each other. A small model like `llama-3.1-8b-instant` may be 90% as good, 5× cheaper and faster. Whether that's acceptable is a product decision you can only make with numbers.

## 6.7 Overfitting and data leakage ⚠️

When I first wrote the detector and the test set together, it scored **100%**, because I wrote test sentences using words I'd just put in the word lists. That's **data leakage**: the test isn't independent of what you built. The score says nothing about real users.

Rules of thumb:
- Write (or collect) test data **before** or **separately from** tuning.
- Keep a **held-out** set you never look at while tuning, and only check it at the end.
- If you tune prompts on the eval set, your eval score becomes optimistic.

## 6.8 How to run

```bash
python -m eval.run_eval                       # detector only, free, offline
python -m eval.run_eval --llm                 # + chrF
python -m eval.run_eval --llm --judge         # + LLM judge
python -m eval.run_eval --llm --judge --model meta-llama/llama-4-maverick-17b-128e-instruct
```

Results are saved to `eval/results/*.json` so you can compare runs.

## 6.9 Exercises

1. Run the eval with two models. Make a small table in the README: model, avg chrF, avg judge, avg latency. **This is a great resume/interview talking point.**
2. Find an example where chrF is low but the translation is actually correct. Why did chrF fail?
3. Add 20 new test sentences from real chats (anonymized!) and re-run.
4. Add a confusion matrix print to the detector section.
