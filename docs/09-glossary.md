# 9. Glossary

| Term | Plain-English meaning |
|---|---|
| **AI / ML / DL** | AI = machines doing "smart" tasks. ML = AI that learns from data instead of hand-written rules. DL (deep learning) = ML with large neural networks. |
| **Neural network** | A function made of layers of simple math operations with millions/billions of adjustable numbers (parameters). |
| **Parameters / weights** | The numbers inside a model that training adjusts. "70B" = 70 billion parameters. |
| **Training** | Adjusting parameters so the model's predictions get better on lots of data. Expensive (GPU clusters, weeks). |
| **Inference** | *Using* a trained model to get outputs. What we do. Cheap per call. |
| **LLM** | Large Language Model: a huge neural network trained to predict the next token. |
| **Transformer** | The neural network architecture behind almost all LLMs (2017, "Attention Is All You Need"). |
| **Attention** | The mechanism that lets a transformer decide which earlier tokens matter for predicting the next one. |
| **Token** | A chunk of text (~4 English characters) that the model reads and writes. |
| **Tokenizer** | Converts text ↔ token IDs. |
| **Context window** | Max tokens the model can consider at once (prompt + answer). |
| **Prompt** | All the text you send the model. |
| **System prompt** | Developer instructions that set the model's role and rules. |
| **Zero-shot / few-shot** | Asking without examples / with a few examples in the prompt. |
| **Temperature** | Randomness of output. Low = consistent, high = creative. |
| **Top-p** | Another randomness control: only sample from the most likely tokens whose probabilities add up to p. |
| **Max tokens** | Cap on answer length. |
| **Hallucination** | Confident but false or invented output. |
| **Streaming** | Receiving the answer piece by piece as it's generated. |
| **TTFT** | Time To First Token. The main "feels fast" metric. |
| **Throughput** | Tokens generated per second. |
| **SSE** | Server-Sent Events: a simple standard for streaming messages from server to browser over HTTP. |
| **API** | A defined way for programs to talk (here: HTTP + JSON). |
| **API key** | A secret password identifying you to an API (and billing you). |
| **Endpoint** | One URL + method of an API, e.g. `POST /api/analyze`. |
| **JSON** | A text format for structured data: `{"key": "value"}`. |
| **JSON mode / structured output** | Forcing an LLM to answer in valid JSON (optionally matching a schema). |
| **Rate limit** | Max requests/tokens per minute a provider allows. Exceeding it gives HTTP 429. |
| **Open-weights model** | A model whose parameters you can download (Llama, Qwen, Mistral). |
| **MoE (Mixture of Experts)** | Architecture where only some "expert" sub-networks run per token. Big total size, fast inference (Llama 4). |
| **Quantization** | Storing weights with fewer bits (e.g. 4-bit) so models run on smaller hardware, at a small quality cost. |
| **Fine-tuning** | Further training a model on your own data to specialize it. |
| **LoRA** | A cheap fine-tuning method that trains small add-on matrices instead of the whole model. |
| **RAG** | Retrieval-Augmented Generation: look up relevant documents and paste them into the prompt so the model answers from real data. |
| **Embedding** | A list of numbers representing the meaning of a text. Similar meanings give nearby vectors. Used for search and RAG. |
| **Vector database** | A database for fast similarity search over embeddings (FAISS, Chroma, pgvector). |
| **Agent** | An LLM that can call tools (search, database, APIs) in a loop to complete a task. |
| **Tool / function calling** | The model outputs a structured request like "call `get_order_status(id=123)`" and your code runs it. |
| **Prompt injection** | Malicious input that tries to override your instructions. |
| **Guardrails** | Checks on inputs/outputs to block unsafe or off-topic behaviour. |
| **Inference provider** | Company that hosts models behind an API (Groq, Together, Fireworks, OpenRouter). |
| **LPU** | Groq's custom inference chip ("Language Processing Unit"). |
| **Ollama** | Tool to run open models locally on your computer. |
| **Code-mixing** | Mixing two languages in one sentence (Hinglish). |
| **Transliteration** | Converting script, not language: "nenu" → నేను. |
| **Romanization** | Writing a language in Latin/English letters. |
| **Low-resource language** | A language with little digital training data. |
| **NLP** | Natural Language Processing. |
| **Baseline** | A simple method you compare fancy methods against. |
| **Accuracy** | Fraction of correct predictions. |
| **Precision / recall / F1** | Precision = how many predicted positives were right. Recall = how many real positives you found. F1 = their balance. |
| **BLEU / chrF / COMET** | Automatic translation-quality metrics (word n-grams / character n-grams / neural). |
| **LLM-as-a-judge** | Using an LLM to grade outputs. |
| **Overfitting** | Doing great on data you tuned on, worse on new data. |
| **Data leakage** | Test data accidentally influencing what you built, making scores look better than reality. |
| **Held-out set** | Test data you never look at while building. |
| **Async / await** | Python syntax for doing other work while waiting on slow I/O (network). |
| **Generator / yield** | A function that produces values one at a time. |
| **Pydantic** | Python library for validating data shapes. |
| **FastAPI** | Python web framework used here. |
| **Uvicorn** | The server program that runs FastAPI apps. |
| **Docker / container** | Packaging an app with its whole environment so it runs the same anywhere. |
| **Environment variable** | A setting passed to a program from outside its code (used for secrets/config). |
| **Reasoning model** | A model that "thinks" in hidden text before answering (GPT-OSS). More thinking = often better, but slower and more tokens. |
| **TF-IDF** | Term frequency × inverse document frequency: weights a word (or piece of a word) higher when it's frequent in this text but rare overall. |
| **Character n-gram** | A piece of n letters, e.g. "led", "edu". Comparing pieces instead of whole words makes spelling variants match. |
| **Cosine similarity** | How similar two vectors are, from the angle between them: 1 = same direction, 0 = nothing in common. |
| **Stratified split** | Splitting data so each part has the same mix of categories. |
| **Self-preference bias** | An LLM judge rating its own outputs too kindly. Fix: use a different judge model. |
| **Luck baseline** | Re-running the unchanged setup to see how much results change by chance, before crediting a change with an improvement. |
| **Error analysis** | Reading and grouping the failures to find out *why* the model fails, before trying fixes. |
| **Rate limiting** | Capping how many requests a client can make per minute or day, to protect cost and quota. |
| **CI (continuous integration)** | Automatically running the tests on every push (here: GitHub Actions). |
