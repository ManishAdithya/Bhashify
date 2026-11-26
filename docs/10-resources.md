# 10. Hand-picked learning resources (all free)

Don't try to do everything. ⭐ = do this first. Search the title if a link ever moves.

## A. Understand LLMs (no maths needed)

- ⭐ **Andrej Karpathy, "Intro to Large Language Models"** (YouTube, ~1 h). The best single overview by one of the field's best teachers.
- ⭐ **3Blue1Brown, "Neural Networks" series** (YouTube; includes "But what is a GPT?" and "Attention in transformers, visually explained"). Beautiful visual intuition.
- **Andrej Karpathy, "Deep Dive into LLMs like ChatGPT"** (YouTube, ~3.5 h). How models are trained, tokenization, hallucinations. Watch after the intro.
- **Jay Alammar, "The Illustrated Transformer"** (jalammar.github.io). Classic illustrated explanation.
- **"Attention Is All You Need"** (Vaswani et al., 2017, arxiv.org/abs/1706.03762). The transformer paper. Skim it once you've seen the videos, just to know it.

## B. Build with LLMs (what this project is)

- ⭐ **DeepLearning.AI, "ChatGPT Prompt Engineering for Developers"** (free short course, ~1.5 h, with Andrew Ng). Concepts apply to Llama too.
- ⭐ **Groq docs** (console.groq.com/docs): quickstart, models list, rate limits, JSON mode, tool use.
- **Anthropic prompt engineering guide** (docs.anthropic.com, "Prompt engineering overview") and **OpenAI prompt engineering guide** (platform.openai.com/docs/guides). Both are excellent and model-agnostic.
- **Meta Llama docs** (llama.com/docs). Model cards, prompt formats, responsible use guide.
- **DeepLearning.AI short courses**: "Building Systems with the ChatGPT API", "Functions, Tools and Agents", "LangChain: Chat with Your Data" (RAG). Free, 1–2 h each.
- **Hugging Face, "LLM Course"** (huggingface.co/learn). Transformers library, fine-tuning, the open-model ecosystem.

## C. Python and backend skills

- ⭐ **Python for Everybody** (Dr. Chuck, py4e.com / YouTube / Coursera audit). If you're new to Python.
- ⭐ **FastAPI official tutorial** (fastapi.tiangolo.com/tutorial). One of the best framework tutorials anywhere.
- **Real Python, "Async IO in Python: A Complete Walkthrough"**. For `async`/`await`.
- **MDN, "Using server-sent events"** (developer.mozilla.org). The SSE standard.
- **MDN, "Using the Fetch API"** and **"Streams API"**. What `app.js` does.
- **Docker, "Get started"** guide (docs.docker.com/get-started).
- **Git**: "Pro Git" book (git-scm.com/book), chapters 1–3.

## D. Indian-language NLP (your project's domain)

- ⭐ **AI4Bharat** (ai4bharat.org / their GitHub). India's leading open Indic-NLP lab: IndicTrans2 (translation), IndicXlit (transliteration), IndicBERT, datasets. Look at what they've built.
- **Google Dakshina dataset** (search "Dakshina dataset GitHub"). Romanized + native script text for 12 South Asian languages. Perfect for training a better detector.
- **LinCE benchmark** (ritual.uh.edu/lince). Benchmark for code-switching tasks (language ID, sentiment, NER).
- **Bhashini** (bhashini.gov.in). Government of India's language-AI mission; good context for "why this matters".
- **Sarvam AI** and **Krutrim**. Indian companies building Indic LLMs. Good to know for interviews in India.
- Search Google Scholar for "code-mixed Telugu English" and "Hinglish translation" to see academic work. Reading 1–2 abstracts gives you vocabulary.

## E. Evaluation

- **Popović (2015), "chrF: character n-gram F-score for automatic MT evaluation"**. Short paper; you implemented it.
- **"Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena"** (Zheng et al., 2023). Why LLM judges work and where they're biased.
- **Hamel Husain's blog posts on LLM evals** (hamel.dev). Very practical "how to actually evaluate your AI product" advice.

## F. When you want to go deeper (ML foundations)

- **Andrew Ng, "Machine Learning Specialization"** (Coursera; audit for free). The classic foundation.
- **fast.ai, "Practical Deep Learning for Coders"** (course.fast.ai). Top-down, code-first.
- **Andrej Karpathy, "Neural Networks: Zero to Hero"** (YouTube). Build a GPT from scratch in Python. Hard but transformative.
- **"Let's build the GPT Tokenizer"** (Karpathy). Explains why Indian languages cost more tokens.

## G. Stay current (the field moves monthly)

- Groq / Meta / Hugging Face blogs for new open models.
- **LMArena** (formerly Chatbot Arena) leaderboard, to see which models people prefer.
- **Artificial Analysis** (artificialanalysis.ai) for speed, price and quality comparisons across providers. Useful when picking a model.
