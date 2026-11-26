# Telglish dataset

Hand-checked Telglish (romanized, code-mixed Telugu) → English pairs used to **guide** the model and to **measure** it.

## Files

| File | What it is |
|---|---|
| `telglish.jsonl` | 300 drafted sentences across 20 categories, plus any real messages added during review |
| `negatives.jsonl` | 18 non-Telugu messages (Hindi, Tamil, Kannada, Malayalam, Bengali, Marathi, English). The detector must say "not Telugu" for these |
| `cache/` | Downloaded Telugu-script samples (gitignored, see below) |

Each row of `telglish.jsonl`:

```json
{"id": "tg-06", "text": "aadu ninna nunchi phone ethatledu", "reference": "He hasn't been picking up the phone since yesterday.",
 "category": "telangana", "dialect": "telangana", "split": "test", "status": "ok", "source": "drafted"}
```

- **category**: 20 topics × 15 sentences: daily chat, family, friends' slang, college, office, shopping, payments, travel, health, food, movies/cricket, phone/tech, emotions, polite requests, Telangana, Andhra, Rayalaseema, very short messages, long messy messages, and Telugu script.
- **dialect**: `neutral`, `telangana`, `andhra` or `rayalaseema`.
- **split**: `pool` (160) or `test` (140), see below.
- **status**: `draft` → reviewed as `ok`, `fixed` or `rejected`.
- **source**: `drafted` or `user` (real messages added by the reviewer).

## Two splits, never mixed

| Split | Used for | Rule |
|---|---|---|
| **pool** | Examples shown to the model at runtime | The app may read it |
| **test** | Measuring accuracy (`eval/run_eval.py`) | The app must **never** see it |

If a test sentence leaked into the pool or into a prompt's few-shot examples, the model would have seen the answer and the score would be inflated (**data leakage**). `tests/test_data.py` fails if that ever happens.

The split is **stratified**: within each category, sentences alternate between pool and test, so both splits have the same mix of topics and dialects. Real messages added during review always go to **test**, because real data makes the score most honest.

## How it was made

1. **Drafted** with deliberate variety: spelling variants (`ledu`/`ledhu`), slang, three dialects, very short and very long messages, Telugu script and mixed script.
2. **Reviewed by a native Telugu speaker** with the local review tool. Every sentence is approved, corrected or rejected:

   ```bash
   uvicorn tools.review_app:app --port 8001
   ```

   Then open <http://localhost:8001>.
3. **Topped up with real messages** from everyday chats (names and numbers removed).

Until review is complete, eval scores are marked *provisional*.

## Telugu-script test pairs

The "Convert to Telugu script" mode is tested on short sentences from the public [`indiehackers/tenglish_dataset`](https://huggingface.co/datasets/indiehackers/tenglish_dataset) (`telugu_asr` config). Its Telugu-script side is a reliable reference. Its romanized side is machine-generated and often unnatural, so it's a hard test and is **not** used for English translation.

The dataset card lists no license, so these rows are **not stored in this repo**. `eval/native_sample.py` downloads a fixed, seeded sample when you run the eval and caches it in `data/cache/`.

## Limitations

- 300 sentences can't cover every dialect, slang word or spelling, so the test set gives an *estimate*, roughly ±7% on 140 rows.
- Drafted sentences are cleaner than real chat. That's why real messages are added to the test set.
- One reviewer means one person's judgment on dialect and nuance.
