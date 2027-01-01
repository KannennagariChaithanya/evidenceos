# Evaluation Report (actual run, sample corpus)

Benchmark: 200 questions, categories {'factual': 90, 'temporal': 40, 'comparison': 15, 'contradiction': 15, 'multi_document': 15, 'unanswerable': 25}

| System | Context Recall | Context Precision | Faithfulness* | Citation Acc. | Answer Contains Expected | Abstention Acc. | Mean Latency ms |
|---|---|---|---|---|---|---|---|
| basic_vector | 0.9543 | 0.1503 | None | None | 0.9543 | 0 | 0.4265 |
| hybrid | 0.9714 | 0.1524 | None | None | 0.9714 | 0 | 1.4636 |
| hybrid_rerank | 0.9886 | 0.1546 | None | None | 0.9886 | 0 | 2.1058 |
| graph_augmented | 1.0 | 0.1533 | None | None | 1.0 | 0 | 2.8528 |
| agentic | 1.0 | 0.156 | 0.9429 | 0.9429 | 0.9143 | 0.8 | 17.622 |

*Faithfulness = verified-claim ratio (defined proxy, not RAGAS). Retrieval-only systems cannot abstain (0 by construction).

## Failure analysis (sample)

- [basic_vector/comparison] How did the monitor allowance change across Remote Work Policy versions? (expected: 400 dollars)
- [basic_vector/contradiction] Is there a contradiction about password length between Security Policy and Security Handbook? (expected: 12 characters)
- [basic_vector/comparison] How did the monitor allowance change across Remote Work Policy versions? Cite the source. (expected: 400 dollars)
- [basic_vector/contradiction] Is there a contradiction about password length between Security Policy and Security Handbook? Cite the source. (expected: 12 characters)
- [basic_vector/comparison] How did the monitor allowance change across Remote Work Policy versions? Include the document version. (expected: 400 dollars)
- [basic_vector/contradiction] Is there a contradiction about password length between Security Policy and Security Handbook? Include the document version. (expected: 12 characters)
- [basic_vector/contradiction] According to company policy, is there a contradiction about password length between Security Policy and Security Handbook? (expected: 12 characters)
- [basic_vector/contradiction] According to company policy, is there a contradiction about password length between Security Policy and Security Handbook? Cite the source. (expected: 12 characters)
- [hybrid/comparison] How did the monitor allowance change across Remote Work Policy versions? (expected: 400 dollars)
- [hybrid/comparison] How did the monitor allowance change across Remote Work Policy versions? Cite the source. (expected: 400 dollars)
- [hybrid/comparison] How did the monitor allowance change across Remote Work Policy versions? Include the document version. (expected: 400 dollars)
- [hybrid/contradiction] According to company policy, is there a contradiction about password length between Security Policy and Security Handbook? (expected: 12 characters)
- [hybrid/contradiction] According to company policy, is there a contradiction about password length between Security Policy and Security Handbook? Cite the source. (expected: 12 characters)
- [hybrid_rerank/contradiction] According to company policy, is there a contradiction about password length between Security Policy and Security Handbook? (expected: 12 characters)
- [hybrid_rerank/contradiction] According to company policy, is there a contradiction about password length between Security Policy and Security Handbook? Cite the source. (expected: 12 characters)

Faithfulness = verified-claim ratio (proxy, not RAGAS). Retrieval-only systems cannot abstain, so abstention_accuracy=0 for them by construction. Benchmark generated from sample-corpus facts with paraphrase templates.