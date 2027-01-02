---
title: EVIDENCEOS
emoji: 🔎
colorFrom: indigo
colorTo: cyan
sdk: docker
app_port: 7860
pinned: false
license: mit
short_description: Self-auditing Agentic RAG — verify, challenge, evolve knowledge
---

# EVIDENCEOS — public demo

Autonomous, Self-Auditing, Temporal & Multimodal Agentic RAG Platform:
7 agents, hybrid+graph+temporal retrieval, citation-verified answers,
contradiction detection, self-correction and safe abstention.

This Space runs the full stack in one container (FastAPI + Streamlit,
seeded sample corpus). It works with no keys (extractive generation);
set the Space secret `GROQ_API_KEY` to enable Groq LLM generation
(model `llama-3.3-70b-versatile`, override with `GROQ_MODEL`).

Try: "What is the latest remote work policy?" ·
"Is there a contradiction about password length?" ·
upload your own document with the + button in chat and ask about it.
