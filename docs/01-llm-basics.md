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

## 1.6 Open-weights vs. closed models; why Llama?

| | Open-weights (Llama, Qwen, Mistral, GPT-OSS) | Closed (GPT-5, Claude, Gemini) |
|---|---|---|
| Can you download the model? | Yes | No, API only |
| Run on your own servers / laptop? | Yes (privacy, no vendor lock-in) | No |
| Fine-tune it on your data? | Yes, fully | Limited |
| Quality | Very good, usually a bit behind the frontier | Usually best |

**Llama** is Meta's open-weights model family. *Llama 3.3 70B* has 70 billion parameters (the numbers inside the network). It's a great balance of quality, speed and price, and very good with Indian languages for its size.

**Llama 4** (Scout, Maverick) uses a **Mixture-of-Experts (MoE)** design: the model has many "expert" sub-networks and only activates a few per token. "17B-128E" means about 17B *active* parameters with 128 experts. That makes it fast for its total size. It's in the model dropdown, so **compare it yourself with the eval script.** That's a great thing to talk about in interviews ("I benchmarked Llama 3.3 70B vs Llama 4 Maverick on my test set and found…").

> ⚠️ Model names change. Providers retire old models regularly. If you get "model not found", check [console.groq.com/docs/models](https://console.groq.com/docs/models) and update `LLM_MODELS` in `.env`.

## 1.7 Who runs the model? (Inference providers)

A 70B model needs expensive GPUs. **Inference providers** run them and sell access by the token. **Groq** uses custom chips (LPUs) and is famous for very fast output, which is perfect for a "fast chat-like experience". Others: Together AI, Fireworks, OpenRouter, Cerebras. Locally: **Ollama** runs smaller models (8B) on a laptop.

They nearly all copy OpenAI's API format ("OpenAI-compatible"), which is why our code uses the `openai` Python package with a different `base_url`. **Switching provider = changing two lines in `.env`.**

## Exercise

1. Pick the model `llama-3.1-8b-instant` in the UI and translate the Telugu examples. Then switch to `llama-3.3-70b-versatile`. What does the bigger model get right that the small one misses?
2. Open `app/config.py` and find where temperature and max tokens are set. Change `LLM_MAX_TOKENS=20` and see what happens to long answers (they get cut off mid-sentence).
