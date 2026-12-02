# Telglish dataset

Hand-checked Telglish (romanized, code-mixed Telugu) → English pairs used to **guide** the model and to **measure** it.

## Files

| File | What it is |
|---|---|
| `telglish.jsonl` | 300 LLM-drafted, human-reviewed sentences across 20 categories, plus any real messages added during review |
| `negatives.jsonl` | 18 non-Telugu messages (Hindi, Tamil, Kannada, Malayalam, Bengali, Marathi, English). The detector must say "not Telugu" for these |
| `kb/shopkart_help.jsonl` | 28 English help-centre articles for **ShopKart, a fictional shop**, used by the grounded support agent (see below) |
| `support_questions.jsonl` | 65 Telglish customer questions for the support agent: 53 with the article(s) that answer them, 12 that no article answers |
| `summary_chats.jsonl` | 15 drafted Telglish group chats for the summary test (`eval/summary_eval.py`): the messages, the facts a summary must contain, chatter to leave out, and what each chat tests. Not yet reviewed (`"reviewed": false`) |
| `slang.jsonl` | Chat expressions ("sare le", "lite teesko") with possible meanings, tones and examples. Given to the model as a reference, never as word replacements. Only entries with `"reviewed": true` are used; the rest are drafts waiting for a native speaker (see `app/slang.py`) |
| `cache/` | Downloaded Telugu-script samples and article embeddings (gitignored) |

Each row of `telglish.jsonl`:

```json
{"id": "tg-06", "text": "aadu ninna nunchi phone ethatledu", "reference": "He hasn't been picking up the phone since yesterday.",
 "category": "telangana", "dialect": "telangana", "split": "test", "status": "ok", "source": "drafted"}
```

- **category**: 20 topics × 15 sentences: daily chat, family, friends' slang, college, office, shopping, payments, travel, health, food, movies/cricket, phone/tech, emotions, polite requests, Telangana, Andhra, Rayalaseema, very short messages, long messy messages, and Telugu script.
- **dialect**: `neutral`, `telangana`, `andhra` or `rayalaseema`.
- **split**: `pool` (160) or `test` (140), see below.
- **status**: `ok`, `fixed` or `rejected` (`draft` before review).
- **reviewed**: `true` only if a native speaker actually checked this row. The rest were accepted without review.
- **source**: `drafted` (written by an LLM, then reviewed) or `user` (real messages added by the reviewer).

## Two splits, never mixed

| Split | Used for | Rule |
|---|---|---|
| **pool** | Examples shown to the model at runtime | The app may read it |
| **test** | Measuring accuracy (`eval/run_eval.py`) | The app must **never** see it |

If a test sentence leaked into the pool or into a prompt's few-shot examples, the model would have seen the answer and the score would be inflated (**data leakage**). `tests/test_data.py` fails if that ever happens.

The split is **stratified**: within each category, sentences alternate between pool and test, so both splits have the same mix of topics and dialects. Real messages added during review always go to **test**, because real data makes the score most honest.

## How it was made

1. **Drafted with the help of an LLM** to cover many topics and dialects quickly, with deliberate variety: spelling variants (`ledu`/`ledhu`), slang, three dialects, very short and very long messages, Telugu script and mixed script.
2. **Reviewed by a native Telugu speaker** with the local review tool. Every sentence is approved, corrected or rejected:

   ```bash
   uvicorn tools.review_app:app --port 8001
   ```

   Then open <http://localhost:8001>.
3. **Real messages** from everyday chats (names and numbers removed) can be added with the tool's "Add your own" tab. They always go to the test split.

**Current state:** all 300 drafted sentences were reviewed by a native Telugu speaker, and none needed corrections or rejection. No real messages have been added yet.

## Support agent: help centre and questions

`kb/shopkart_help.jsonl` is a small, invented help centre (orders, returns, refunds, UPI, COD, wallet, login, fraud…). ShopKart is fictional: every policy, fee and time limit was written for this project, so the agent can be checked against a known source. There are deliberately **no phone numbers**, so an agent that "helpfully" invents one is caught.

Each row of `support_questions.jsonl`:

```json
{"id": "sq-19", "text": "dabbulu cut ayyayi kani order place avvaledu", "gold": ["kb-08"],
 "expected": "Don't pay again; auto refund to same method in 5-7 working days if not confirmed in 30 minutes",
 "category": "mixed"}
```

- **gold**: the article(s) that answer it. Empty means no article does, and the agent should say it doesn't know.
- **expected**: what a correct answer contains, for the judge.
- **category**: `mixed`, `short`, `spelling`, `dialect`, `abbreviation`, `polite`, `script` (Telugu script), `trap` (tempts the model to invent something), `unanswerable`.

**Status: drafted, not yet reviewed.** The questions were written with an LLM, like the translation set. They need a native speaker's check, especially the dialect ones, before the scores are final. They also lean on English words ("refund", "OTP"), which makes word-matching search look better than it would on real chat.

## Telugu-script test pairs

The "Convert to Telugu script" mode is tested on short sentences from the public [`indiehackers/tenglish_dataset`](https://huggingface.co/datasets/indiehackers/tenglish_dataset) (`telugu_asr` config). Its Telugu-script side is a reliable reference. Its romanized side is machine-generated and often unnatural, so it's a hard test and is **not** used for English translation.

The dataset card lists no license, so these rows are **not stored in this repo**. `eval/native_sample.py` downloads a fixed, seeded sample when you run the eval and caches it in `data/cache/`.

## Limitations

- 300 sentences can't cover every dialect, slang word or spelling, so the test set gives an *estimate*, roughly ±7% on 140 rows.
- **LLM-written text is cleaner than real chat:** fewer typos, tidier punctuation, more complete sentences. A perfect pass rate in review points the same way. Treat scores on the drafted test set as an **upper bound** on real-world accuracy; real messages (`source: user`) make the test harder and more honest.
- The drafting model may have blind spots in regional phrasing, especially Telangana and Rayalaseema. Review reduces this, but one reviewer means one person's judgment on dialect and nuance.
