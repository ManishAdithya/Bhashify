# 5. The NLP problem: romanized, code-mixed Indian text

This is the *domain* of your project. Knowing it well makes you sound like someone who understands the problem, not just someone who called an API.

## 5.1 Key terms

- **Script**: the writing system. Telugu script (తెలుగు), Devanagari (हिन्दी), Latin/Roman (abc).
- **Romanization / transliteration**: writing a language in another script. "nenu" = నేను. *Transliteration* changes the script; *translation* changes the language.
- **Code-mixing / code-switching**: mixing two languages in one sentence. "nenu **order** chesanu kani **delivery** raledu" mixes Telugu grammar with English nouns.
- **Hinglish, Tenglish/Telglish, Tanglish, Kanglish, Manglish, Benglish**: informal names for these mixes.
- **NLP (Natural Language Processing)**: the field of getting computers to work with human language.
- **Low-resource language**: a language with little digital training data. Romanized Telugu is low-resource *even though* Telugu has 80+ million speakers.

## 5.2 Why is this hard?

1. **No standard spelling.** "what" in Telugu: `enti`, `yenti`, `enti?`, `entii`, `ent`. "How": `ela`, `yela`, `ala`. Every user invents their own spelling.
2. **Shared words across languages.** `illa` means "no" in Tamil, Kannada *and* Malayalam. `nee` = "you" in Tamil/Malayalam and "your" in Telugu. `kal` = yesterday *and* tomorrow in Hindi.
3. **Lost information.** Roman letters can't distinguish sounds that Indian scripts do (short vs. long vowels, retroflex consonants: త vs ట both become "t").
4. **English words with Indian grammar**: "order chesanu" (= "did order"), "cancel kar do". The English word has to be understood inside Telugu or Hindi grammar.
5. **Slang, SMS-speak and emojis**: "plz", "nt" (not), "msg", "k", "ra/da/bro".
6. **Little labelled data.** Few datasets of "romanized Telugu → English" pairs exist compared to French → English.

## 5.3 How people solved it before LLMs, and now

| Era | Approach | Problem |
|---|---|---|
| Rules + dictionaries | Word lists, transliteration rules | Breaks on spelling variants |
| Statistical / classic ML | Train classifiers on n-gram features | Needs labelled data per language pair |
| Neural seq2seq | Train a translation model (e.g. AI4Bharat's IndicTrans2, IndicXlit for transliteration) | Usually expects native script; needs a pipeline: transliterate → translate |
| **LLMs (this project)** | One general model + good prompt | Can hallucinate; costs per token; quality varies by language |

A strong production design often **combines** them: a cheap fast classifier for routing, transliteration models for native-script output, and an LLM for understanding intent. Our app does a small version: `detect.py` (rules) feeds a hint into the LLM.

## 5.4 Our rule-based detector (`app/detect.py`)

It's a **bag-of-words classifier with hand-picked features**:
1. Split text into lowercase words (tokenize).
2. Count how many words appear in each language's marker list.
3. Highest count wins. Confidence = winner's share of the top two scores.

On our test set it gets **92%** (23/25). The two failures teach a lot:
- `"ochesa bro, gate daggara unna"`: Telugu, but every Telugu word here is a colloquial form not in our list. **Coverage problem.**
- `"saapteengala?"`: one long Tamil word with suffixes glued on. **Morphology problem.** Dravidian languages stack suffixes ("saapdu" eat + "-tteenga" you(respectful) + "-la" question).

**Better detectors you could build** (great next steps):
- **Character n-grams** instead of whole words: "-anu", "-indi", "-aru" endings are very Telugu; "-ga", "-la" endings are Tamil-ish. This handles unseen words and spelling variants.
- **Train a classifier** (Naive Bayes / logistic regression in scikit-learn) on labelled data such as Google's *Dakshina* dataset, which has romanized text for 12 South Asian languages.
- **Use the LLM's own detection** from `/api/analyze`, and compare it against the rules on the eval set.

## 5.5 Why this matters for business

- India has hundreds of millions of internet users, and a large share prefer their own language. Much of it gets typed in Roman script because English keyboards are the default.
- **Vernacular customer support**: banks, e-commerce, food delivery and telecom get thousands of messages like "na payment cut ayindi kani order raledu". Routing them correctly (intent + urgency) saves money and makes customers happier. That's exactly what the *Insights* panel shows.
- Also: content moderation, social-media analytics, voice-assistant transcripts, and accessibility for users who aren't comfortable in English.

## 5.6 Exercises

1. Make the two failing eval cases pass by adding words to `LEXICON`, then re-run `python -m eval.run_eval`. Then ask yourself: did you just **overfit** to the test set? (See doc 6.)
2. Implement a character-trigram scorer as a second detector and compare accuracy.
3. Try the *Native script* mode on 5 sentences and check the output with a native speaker (friend or family). Note which errors happen. This is **human evaluation**.
