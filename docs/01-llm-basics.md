# 1. LLM basics: what is actually happening?

## 1.1 What is a Large Language Model?

An LLM is a giant mathematical function (a **neural network**) trained on trillions of words from the internet, books and code. Its one job during training was:

> Given some text, **predict the next token**.

"The capital of France is" → `Paris` (very likely), `a` (less likely), `banana` (very unlikely).

To get *really* good at predicting the next word across all of the internet, the model is forced to learn grammar, facts, reasoning patterns, and **many languages, including romanized Telugu and Hindi**, because people write those on social media, forums and YouTube comments. That's why Llama can understand "nenu repu vastanu" even though nobody wrote a Telugu-translation program.

**Generating** text is just repeating the prediction: predict one token, append it, predict the next, and so on. This is also why **streaming** is natural (doc 3): the model produces the answer one token at a time anyway.

## 1.2 Tokens

Models don't see letters or words. They see **tokens**, which are chunks of text typically 3–4 characters long in English.

```
"I placed an order"   →  ["I", " placed", " an", " order"]          4 tokens
"nenu ninna chesanu"  →  ["n", "enu", " n", "inna", " ches", "anu"]  ~6 tokens (illustrative)
```

Why you care:
- **Pricing and limits are in tokens.** Groq's free tier limits tokens per minute.
- **Romanized Indian text uses more tokens** than English for the same meaning, because the tokenizer was mostly trained on English. So it costs more and is slower. That's a real fairness issue in AI worth mentioning in interviews.
- The `max_tokens` setting (`app/config.py`) caps the *answer* length.

Try it: search "OpenAI tokenizer" or "tiktokenizer" and paste a Telugu sentence.

## 1.3 The context window

The model can only "see" a limited number of tokens at once: system prompt + examples + chat history + your message + its answer. This is the **context window** (Llama 3.3 70B: 128k tokens). The API is **stateless**: it remembers nothing between calls. A chatbot "remembers" only because the app **resends the history** each time. See `history` in `app/prompts.py → build_messages` and `MAX_HISTORY_TURNS` in `config.py`, which trims old turns so we don't overflow the window or waste tokens.

## 1.4 Temperature: creativity vs. consistency

When predicting, the model gets a probability for every possible next token. **Temperature** changes how it picks:

| Temperature | Behaviour | Good for |
|---|---|---|
| 0 – 0.3 | Almost always picks the most likely token. Consistent, "boring". | Translation, classification, JSON |
| 0.7 – 1.0 | More random, more varied. | Creative writing, brainstorming |

We use 0.3 for chat and 0.1 for JSON analysis. **Exercise:** set `LLM_TEMPERATURE=1.2` in `.env`, restart, and translate the same sentence 3 times.

## 1.5 Hallucinations

LLMs produce *plausible* text, not *verified* text. They can confidently invent facts, such as a refund policy that doesn't exist. Our support prompt explicitly says "You cannot actually look up orders" for this reason. Mitigations: clear instructions, giving the model the real data (that's what **RAG** does, see doc 11), and evaluation.

## 1.6 Open-weights vs. closed models; which model and why?

| | Open-weights (Llama, Qwen, Mistral, GPT-OSS) | Closed (GPT-5, Claude, Gemini) |
|---|---|---|
| Can you download the model? | Yes | No, API only |
| Run on your own servers / laptop? | Yes (privacy, no vendor lock-in) | No |
| Fine-tune it on your data? | Yes, fully | Limited |
| Quality | Very good, usually a bit behind the frontier | Usually best |

**This project uses GPT-OSS-120B**, OpenAI's open-weights model. It's a **Mixture-of-Experts (MoE)** model: it has many "expert" sub-networks and only activates a few per token, so it's fast for its 120 billion total parameters.

It's also a **reasoning model**: it "thinks" in hidden text before answering. The `LLM_REASONING_EFFORT` setting controls how long: "low" gives about 0.5 s to the first token, "medium" is slower but fixed more translation errors in our experiment (see `eval/RESULTS.md`). The hidden reasoning tokens count toward cost and rate limits.

**How it was chosen:** the project started on Meta's **Llama 3.3 70B**, until Groq retired all its Llama models mid-project. The available models were then tested side by side on real Telglish: Qwen translated `bey` (dude) as "girl", and GPT-OSS-20B accepted Tamil sentences as Telugu, while GPT-OSS-120B handled both. Choosing a model **on evidence, not on reputation**, is a good interview story.

> ⚠️ Model names change. Providers retire old models regularly (it happened in this project). If you get "model not found", check [console.groq.com/docs/models](https://console.groq.com/docs/models) and update `LLM_MODEL` / `LLM_MODELS` in `.env`.

## 1.7 Who runs the model? (Inference providers)

A 70B model needs expensive GPUs. **Inference providers** run them and sell access by the token. **Groq** uses custom chips (LPUs) and is famous for very fast output, which is perfect for a "fast chat-like experience". Others: Together AI, Fireworks, OpenRouter, Cerebras. Locally: **Ollama** runs smaller models (8B) on a laptop.

They nearly all copy OpenAI's API format ("OpenAI-compatible"), which is why our code uses the `openai` Python package with a different `base_url`. **Switching provider = changing two lines in `.env`.**

## Exercise

1. Pick `openai/gpt-oss-20b` in the UI and translate the example sentences. Then switch to `openai/gpt-oss-120b`. What does the bigger model get right that the smaller one misses?
2. Open `app/config.py` and find where temperature and max tokens are set. Change `LLM_MAX_TOKENS=20` and see what happens to long answers (they get cut off mid-sentence).
