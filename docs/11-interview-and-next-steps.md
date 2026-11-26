# 11. Presenting the project, interview prep, and what to build next

## 11.1 The 30-second pitch

> "Most Indians type their language in English letters mixed with English words, like 'nenu order chesanu kani raledu'. Standard translation tools fail on that. I built AIRomanizer, a FastAPI app on Llama 3.3 70B via Groq, that translates and *understands* this kind of text across seven Indian languages. It streams answers token by token with sub-second time to first token, can reply in the user's own style as a support agent, and extracts intent, sentiment and urgency as JSON for support-ticket routing. I evaluated it with a labelled test set using chrF and LLM-as-a-judge, and compared Llama 3.3 against Llama 4."

## 11.2 Demo script (2 minutes)

1. Translate mode → click the Telugu example. Point at the streaming and the TTFT number.
2. Explain mode → a Tamil sentence. Show the word-by-word breakdown.
3. Native script → show తెలుగు output.
4. Support mode → "bhai mera refund abhi tak nahi aaya, 10 din ho gaye". It replies in Hinglish.
5. Click **Analyze** → intent `refund`, sentiment `negative`, urgency `high`. "This is what a ticketing system would consume."
6. Switch model in the dropdown. "Provider-agnostic. I benchmarked models with my eval script."

## 11.3 Likely interview questions (practise answering out loud)

**About LLMs**
1. *What is a token, and why does it matter for Indian languages?* (doc 1.2: cost, speed, fairness)
2. *What does temperature do? What did you set it to and why?* (0.3, translation needs faithfulness)
3. *What is a context window? How does your chatbot remember previous messages?* (resend history; trimmed to N turns)
4. *What's the difference between Llama 3.3 70B and Llama 4 Maverick?* (dense vs. MoE; active vs. total parameters)
5. *Open-weights vs. closed models: when would you choose each?*
6. *What are hallucinations and how did you reduce them?*

**About your design**
7. *Why streaming? How does it work end to end?* (TTFT; `stream=True` → async generator → SSE → fetch reader with buffering)
8. *Why SSE and not WebSockets?*
9. *Why a backend at all? Why not call Groq from the browser?* (API key secrecy, validation, rate limiting)
10. *Walk me through your prompt.* (persona, rules, few-shot, output contract, detector hint)
11. *How do you get reliable JSON out of an LLM?* (JSON mode + schema in the prompt + `json.loads` with error handling; mention strict schema / structured-output features)
12. *Why have a rule-based detector if the LLM can detect language?* (instant, free, baseline, hint)
13. *How would you switch to a different provider or a self-hosted model?* (OpenAI-compatible base URL)

**About quality**
14. *How do you know your translations are good?* (test set, chrF, LLM judge, human eval; their pros and cons)
15. *What's a weakness of chrF / BLEU?* (paraphrases)
16. *What's data leakage? Did you run into it?* (Yes: 100% → 92% story, doc 6.7. Interviewers love honest stories like this.)

**About production**
17. *How would you scale this to 1 million messages a day?* (async server, multiple workers/replicas, caching repeated queries, smaller model for routing + big model when needed, batching for offline jobs, monitoring)
18. *What could go wrong in a real customer-support deployment?* (hallucinated policies, prompt injection, privacy/PII, wrong language replies, cost spikes)
19. *How would you reduce cost?* (smaller model, shorter prompts/fewer examples, caching, limit max_tokens)

## 11.4 Ideas to extend it (pick 1–2, each is a strong talking point)

| Idea | What you'd learn | Difficulty |
|---|---|---|
| **Voice input**: browser speech-to-text (Web Speech API) or Whisper via Groq | Speech AI, multimodal | ⭐⭐ |
| **Reverse direction**: English → romanized Telugu/Hindi (for replies to customers) | Prompting for generation | ⭐ |
| **Better language detector**: character n-grams + scikit-learn, trained on Dakshina | Classic ML, training/test splits | ⭐⭐ |
| **RAG support bot**: put a fake FAQ/refund policy in a vector DB and answer from it | Embeddings, retrieval, grounding | ⭐⭐⭐ |
| **Tool calling**: a `get_order_status(order_id)` function with a fake orders DB the model can call | Agents, function calling | ⭐⭐⭐ |
| **Batch mode**: upload a CSV of customer messages → get a CSV with translation, intent, urgency | Data pipelines, async concurrency | ⭐⭐ |
| **Dashboard**: chart of intents and sentiment across many messages | Data viz, analytics | ⭐⭐ |
| **Fine-tune a small model** (e.g. Llama 3.2 3B with LoRA) on translation pairs and compare it with the 70B + prompt | Fine-tuning, Hugging Face, GPUs (Colab) | ⭐⭐⭐⭐ |
| **Caching**: identical inputs return a cached answer instantly | Caching, cost optimization | ⭐ |
| **Rate limiting + GitHub Actions CI + live deployment** | Production engineering | ⭐ |
| **Streamlit / Gradio version** | Fast AI-demo tooling widely used in the industry | ⭐ |

## 11.5 Make the GitHub repo shine

- README with a GIF of streaming (record with ScreenToGif / Kap / LICEcap).
- Live demo link at the top.
- A results table from your eval runs (model × chrF × judge × latency).
- Green CI badge.
- Clean commit history with meaningful messages ("Add Explain mode with word-by-word breakdown", not "update").
