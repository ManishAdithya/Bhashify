# Evaluation results

All numbers below come from saved runs of [`run_eval.py`](run_eval.py) and [`compare_strategies.py`](compare_strategies.py). Everything was measured on the **held-out test split** of the [Telglish dataset](../data/README.md), which the app never sees.

**Setup:** sections 1–5 use GPT-OSS-120B on Groq, reasoning effort "low", temperature 0.3; section 6 compares Gemini Flash-Lite, now the default. Translations are graded by a **different** model (Qwen 3.8 27B) as the judge. "Correct" means a judge score of 4 or 5 out of 5 (meaning preserved).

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

## 6. A different model: Gemini Flash-Lite (now the default)

Every prompting strategy left the dialect words unfixed, which pointed to a model knowledge gap. So the same pipeline (retrieval + Telugu-script step), prompts and judge were run on **Gemini Flash-Lite** (`gemini-flash-lite-latest`, Google's free tier).

**First, the 32 sentences GPT-OSS gets wrong:** Gemini got all 32 right, including the dialect words no prompt had fixed: `aadu… ethatledu` ("he isn't picking up"), `sanchi pattuko` ("hold this bag"), `kodi pandelu` ("cockfights"), `yerugudu` ("I know him").

**Then the full 140-sentence test set** (29 Nov 2026), to check it keeps what GPT-OSS gets right:

| | GPT-OSS-120B | Gemini Flash-Lite |
|---|---|---|
| **Correct meaning** (judge ≥ 4) | 77.1% (108/140) | **97.1% (136/140)** |
| Average judge score (1–5) | 4.14 | **4.74** |
| Sentences fixed / broken vs GPT-OSS | | 30 fixed, 2 broken |

| Dialect (7 sentences each) | GPT-OSS-120B | Gemini Flash-Lite |
|---|---|---|
| Andhra | 29% | **86%** |
| Telangana | 57% | **100%** |
| Rayalaseema | 71% | **100%** |
| Neutral (119 sentences) | 82% | **97%** |

Biggest category gains: everyday chat 43% → 100%, college and exams 57% → 86%. Office work is the only category that didn't improve (86% for both).

**The 4 sentences Gemini still gets wrong:**
- Two that GPT-OSS got right are near misses the strict judge marks down: "pressure for the deadline" dropped "on us", and "What would I have done without you?" is a question where the reference says "I don't know what I would have done".
- Two are wrong for both models: `notes pampava?` (a request, "Can you send the notes?") became "Did you send the notes?", and `sardutanu` ("I'll arrange it") became "I'll put it away".

**Is the comparison fair?** Same 140 sentences, same prompts and pipeline, and the same third model (Qwen) as judge for both. The test set wasn't drafted by a Gemini model, so Gemini has no "own writing" advantage. The usual caveat stays: the sentences are cleaner than real chat, so 97% is an upper bound.

**Decision:** Gemini Flash-Lite is now the default model whenever a Gemini key is set. If a Gemini call fails because its free daily quota (500 requests) is used up, it's rate-limited or overloaded, the app retries once on GPT-OSS-120B instead of failing. The evaluation scripts turn that fallback off, so a Gemini score is never secretly a GPT-OSS score.

## 7. Grounded support agent: retrieval and hallucinations

Support mode answers customer questions from a small English help centre (`data/kb/`, 28 articles for a fictional shop), citing each fact, and says it has no information when no article answers. It's measured on 65 Telglish questions (`data/support_questions.jsonl`): 53 that an article answers and 12 that none does (off-topic, plausible-but-missing policies, a request for a phone number the help centre doesn't have). **The questions are LLM-drafted and not yet reviewed by a native speaker.**

### Cross-lingual retrieval: Telglish question → English article

| Method | Right article first (hit@1) | In the top 3 given to the agent (recall@3) | MRR |
|---|---|---|---|
| Lexical (BM25 on the raw question) | 81.1% | 90.6% | 0.862 |
| Translate to English, then BM25 | 81.1% | 96.2% | 0.880 |
| **Multilingual embeddings** (`gemini-embedding-2`) | **96.2%** | **100%** | **0.981** |
| Hybrid (translate + embeddings, rank fusion) | 90.6% | 100% | 0.953 |

- **Embeddings win and need no extra LLM call**, so they're the default when a Gemini key is set (`SUPPORT_RETRIEVAL=auto`). Without one, the app translates first.
- **Lexical looks better than it should** because most drafted questions contain English words ("refund", "OTP", "COD"). It fails exactly where there are none: `dabbulu cut ayyayi` (money debited), `entha time padutundi` (how long does it take), and both Telugu-script questions.
- Hybrid was slightly worse than embeddings alone: the translation sometimes pulled in a wrong article that BM25 then ranked high.

### Answers (Gemini Flash-Lite answering, Qwen judging)

| | First run | After fixes |
|---|---|---|
| **Answerable: correct** | 96.2% (51/53) | **100%** (53/53) |
| Answerable: every claim supported by the articles | 100% | **100%** |
| Answerable: cited a correct article | 96.2% | **100%** |
| **Unanswerable: said it has no information** | 75.0% (9/12) | **91.7%** (11/12) |
| Unanswerable: invented nothing | 91.7% | **100%** |

**What the first run found, and the fixes:**
1. **Cut-off answers** (both wrong answers, one unanswerable miss): Gemini's hidden thinking counts against the token limit, and even at "low" effort it sometimes used ~620 of 700 tokens, so replies stopped mid-sentence. Gemini now gets 2,048 extra tokens, and any reply that still hits the limit is marked *"answer cut off"* instead of looking complete.
2. **One hallucination:** asked about shipping to the US, it said "we don't ship to the US". No article says that. "We don't offer X" is a claim too, and the prompt now says so.
3. **A scoring bug:** a correct "no information" reply that also cited the contact article for the handoff wasn't counted as declining.

The remaining miss: asked about a cricket match, it gave the "I only understand Telugu" reply instead of "I can only help with ShopKart". Not a hallucination, but the wrong refusal. A prompt rule fixes it in spot checks (cricket, weather), not yet in a full run.

**GPT-OSS-120B on the same 65 questions** (the fallback model): answerable questions 100% correct, but every claim supported only 96.2% of the time and a correct article cited 92.5%. The bigger gap is on unanswerable questions: it said it had no information only **58.3%** of the time (Gemini: 91.7%). That's another reason Gemini is the default.

**Caveats:** 65 questions is small, and they were drafted, not real. The judge passed one small overclaim (*"ShopKart has no phone number"*, when the article simply lists none), so it can be lenient on claims about what doesn't exist.

## 8. Hard chat messages: typos, short replies, slang, sarcasm

The 140 test sentences are clean and stand alone. Group chat isn't: words lose letters ("mrchpoya", "petku"), replies are one word ("sare") and only make sense next to the earlier messages. So there's a second set of **100 hard messages**, 20 in each of 5 categories. Each comes with the 2–5 messages before it and the meaning in English. The file stays out of git (`data/cache/`); only the scores are here. Model: Gemini Flash-Lite, judge: Qwen, with the GPT-OSS fallback off.

**First run, message alone (as the extension worked then): 75/100.** Of the 25 failures:
- 10 were shortened or voice-typed words. A dropped letter changed the meaning, e.g. a "don't" (`-ku` = `-aku`) became a "do".
- 7 were short replies translated literally ("Okay") when the reference says what it answers ("Okay, I'll give it back").
- 4 were slang and pronouns; 3 were sarcasm.

**What changed:**
1. **Repair in the Telugu-script step.** The pivot must write real Telugu words, so it is told to first restore shortened words to their full form, keep verb endings exactly (`-ku` after a verb = don't, `-poya` = it happened to me), and not read a short word as a name. The prompt's examples are checked against both test sets.
2. **Earlier messages as context.** The extension now sends the 5 messages before the one being translated (senders as letters, A, B, "Me", not names), and both steps see them.
3. **A note next to short replies** (4 words or fewer, with context): say what the reply answers. A rule in the system prompt alone was ignored: short replies stayed "Okay".

| Correct (judge ≥ 4) | Message alone, before | Repair only | Repair + context | **All three** |
|---|---|---|---|---|
| Short replies | 13/20 | 12/20 | 12/20 | **18/20** |
| Typos and voice typing | 9/20 | 11/20 | 14/20 | **14/20** |
| Sarcasm and jokes | 17/20 | 15/20 | 16/20 | **17/20** |
| Dialect and slang | 16/20 | 16/20 | 14/19 | **14/20** |
| Telugu + English script mixed | 20/20 | 19/20 | 19/20 | **19/20** |
| **Total** | **75/100** | 73/100 | 75/99 | **82/100** |

- **The repair rules alone did nothing** (73 vs 75, within noise). They work once the model sees the earlier messages, which tell it what a half-word most likely is: typos went from 9 to 14 of 20.
- **Short replies gained the most** (13 → 18), but only once the note sat next to the message.
- **Dialect and slang dropped by 2** (16 → 14). Slang that depends on the chat still gets a generic reading: `lite teesko, ostunna` ("forget the snacks, I'm coming") became "Don't worry, I'm coming". One or two messages either way is near run-to-run noise, but it's worth watching.
- **The clean test set didn't move:** the full 140 sentences scored **97.1% (136/140)** again with these changes, the same as before.

**Still wrong (18):** shortened words read the wrong way ("hpt" as *hospital*, not *hostel*; `nak petku` as "pack some for me" when it's "don't pack any for me", so the "don't" is still lost here), idioms read literally (`jam ledu` as "no jam" instead of "I'm free"; `lolli` as noise instead of trouble), and sarcasm or teasing taken at face value.

**Caveats:** 100 messages is small, and 20 per category means one message is 5 points. They're harder than average chat by design, so 82% is not the app's everyday accuracy.

### 8b. A slang dictionary, two more rules, and how noisy one run is (2 Dec 2026)

**Slang dictionary** (`data/slang.jsonl`, `app/slang.py`): 20 chat expressions reviewed by a native speaker ("sare le", "lite teesko", "lolli", "pakka", "mama"...), each with possible meanings, tones and two examples. When a message contains one, the entry goes to both model steps as a reference ("pick the meaning that fits this conversation, or none"). Nothing is replaced in the text: "sare le" is "Okay, sounds good" after a plan and "Alright, never mind" after bad news.

Some dictionary entries were written for words that also appear in the test sets, which would make those rows easy. So the evaluation reports rows with a dictionary word separately: 9 of the 100 hard messages, 3 of the 14 user chats and 4 of the 140 test sentences.

**Two more rules for messages with chat context:** praise or "great" right after bad news is sarcasm and should read as sarcasm; and a short "okay" to a request should say what was agreed ("sare" after "don't push now" = "Okay, I won't push now").

| Hard messages, one run each | Before (82/100) | With the dictionary and rules |
|---|---|---|
| Dialect and slang | 14/20 | **17/20** |
| Telugu + English script mixed | 19/20 | **20/20** |
| Sarcasm and jokes | 17/20 | 16/20 |
| Typos and voice typing | 14/20 | 12/20 |
| Short replies | 18/20 | 14/20 |
| **Total** | **82/100** | **79/100** |
| Rows with a dictionary word | | 8/9 |

The 4 test sentences with a dictionary word stayed correct (4/4).

**The drop in short replies was noise, not the new rule.** To check, the 20 short replies were run twice with the first short-reply note and twice with the new one:

| Short replies (20) | Run 1 | Run 2 | Average |
|---|---|---|---|
| First note | 15 | 13 | 14 |
| New note | 17 | 14 | 15.5 |

The same 20 messages scored anywhere from 13 to 18 depending on the run, so a single run can't tell apart changes smaller than about 3 messages on a category, or about 3 points on the 100. The new note helps where it should ("Okay, I'll return it." instead of "Okay"; "It's okay without milk.") and occasionally adds detail the judge marks down ("Okay, I'll come directly to the stop.").

**Decision:** keep the dictionary (a clear gain on slang) and the new rules (no measurable harm, and they fix the sarcasm and "what was agreed" cases seen in real chats).

**Can the noise be removed? Temperature 0 doesn't do it.** The same sets were run twice at temperature 0 (the setting that should make a model repeat itself):

| | Temperature 0.3 (live) | Temperature 0 |
|---|---|---|
| Short replies: identical answer in both runs | 5 of 20 | 5 of 20 |
| User chats: identical answer in both runs | 4 of 14 | 5 of 14 |
| Short replies correct (two runs) | 17, 14 | 14, 16 |
| 100 hard messages | 79 | 77 (8 fixed, 10 broken) |

Three out of four answers still changed between runs, likely because of Gemini's hidden "thinking" step, and accuracy stayed within the noise. A fixed `seed` would be the next tool, but Gemini's OpenAI-compatible endpoint rejects it (HTTP 400). So the live site stays at 0.3, and prompt changes are compared over at least two runs, with ranges reported, as above.

**User chats:** 14 conversations typed by the reviewer in WhatsApp (`data/cache/user_chats.txt`, out of git) scored 7-9 of 14 across runs. Fixed by the new rules: "Super ra nuvvu" after the database was deleted is now "Awesome, great job, man (sarcastic)", and "Sare" after "don't push now" is "Okay, I won't push it now".

**Evaluation key:** the eval scripts now use `GEMINI_EVAL_KEY`, a key from a separate Google project. Gemini's free limit (500 requests a day per model) is counted per project, so testing no longer uses up the live site's quota.

## 9. Chat summaries: kept facts, wrong facts, invented details (2 Dec 2026)

Summaries are the extension's main feature, so they get their own test set: `data/summary_chats.jsonl`, **15 group chats** (102 messages) with the **43 facts** a good summary must contain, the chatter that should stay out of the important details, and what each chat tests:

- a date corrected later in the chat ("monday kaadu, wednesday 2 Dec ki marchindi"), and a cancellation that was itself cancelled
- relative dates to resolve ("repu", "sunday lopala") into real weekdays and dates
- amounts, a UPI id, a phone number and links that must be copied exactly
- sarcasm that must not become a fact, and an important line buried in cricket talk
- a question to a colleague that nobody answers
- a chat where nothing important is said (any "important" detail would be invented)
- Andhra, Telangana and Rayalaseema dialect, and Telugu script mixed with English

**Method** (`eval/summary_eval.py`): the app's summarizer (Gemini Flash-Lite) writes each summary; a different model (Qwen) reads the chat, the summary and the fact list and marks every fact **kept**, **partly**, **missing** or **stated wrongly** (a wrong date, the old value after a correction), lists every claim the chat doesn't support, and flags chatter among the important details. Two runs each, because single runs vary (section 8b).

| | First version | With the open-question rule (2 runs) |
|---|---|---|
| Facts kept | 41/43 (95%) | **43/43 (100%)**, both runs |
| Facts stated wrongly | 0 | **0** |
| Summaries with nothing invented | 15/15 | **15/15** |
| Chatter among important details | 0 | **0** |

**What the first runs found:**
- **One real gap, in both runs:** in the office chat, Sandeep asks Karthik about a bug twice and gets no reply; the summary said Karthik was asked, but not that the question was still open. A rule now tells the summarizer to say so, and it does ("Sandeep asked Karthik to check it (still unanswered/pending update)").
- **Everything else held:** the corrected exam date and the cancelled cancellation came out as the final value; "repu" became the right weekday and date; the UPI id, phone number and links were exact; the sarcasm wasn't taken as a fact; the buried attendance notice was found; and the chat with nothing important got an empty important list.
- **Fixes to the test itself:** one chat was dated on a Friday and said "friday ki" (today or next week?), so it was moved to a Wednesday. The judge made three mistakes (a detail from the chat's name called invented, a correct "tomorrow (Sunday 29 Nov)" called wrong, and chatter in the "left out" line called noise); its instructions now cover those cases and it sees the chat's name.

**Caveats:** the 15 chats were drafted by an LLM and are short (6–10 messages); real groups are longer and messier, so 100% is an upper bound, not everyday accuracy. They haven't been reviewed by a native speaker yet (`"reviewed": false`). The judge also accepted one borderline case ("followed up for an update" for "still unanswered"). Next: real, consented group chats, and longer ones that need the multi-part summarizer.

## How to reproduce

```bash
python -m eval.run_eval --judge --retrieval-k 0     # without retrieval
python -m eval.run_eval --judge                     # with retrieval (default k = 4)
python -m eval.run_eval --native 50                 # Telugu-script mode
python -m eval.compare_strategies eval/results/<run>.json
python -m eval.run_eval --judge --skip-detection --checkpoint eval/results/full.jsonl  # resumable
python -m eval.run_eval --model gemini-flash-lite-latest --judge --only-failing eval/results/<run>.json
python -m eval.support_eval --retrieval-only        # compare the 4 search methods
python -m eval.support_eval --model gemini-flash-lite-latest --checkpoint eval/results/support.jsonl
python -m eval.real_eval data/cache/real_messages.txt --context --checkpoint eval/results/real.jsonl  # section 8
python -m eval.summary_eval --checkpoint eval/results/summary.jsonl   # section 9
python -m eval.real_eval data/cache/real_messages.txt --context --category short_reply --short-note v1 --checkpoint eval/results/ab.jsonl  # 8b
python -m eval.run_eval --judge --skip-detection --ids frn-04,tech-08,tg-04,long-06 --checkpoint eval/results/dict.jsonl  # 8b
```

A full 140-sentence run with a judge uses roughly 200k tokens, about one day of Groq's free tier. With `--checkpoint`, a run stopped by the limit continues where it left off when started again.
