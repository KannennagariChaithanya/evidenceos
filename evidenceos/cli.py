"""CLI: seed / query / eval / demo / serve"""
import argparse, json
from .store import Store
from .retrieval import RetrievalEngine
from .agents import Agents, state_to_dict
from .sample_data import seed_sample_corpus
from .evaluation import run_evaluation
from .config import settings

def main():
    p = argparse.ArgumentParser(prog="evidenceos")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("seed")
    q = sub.add_parser("query"); q.add_argument("text"); q.add_argument("--as-of", default=None)
    e = sub.add_parser("eval"); e.add_argument("--limit", type=int, default=None)
    sub.add_parser("demo")
    sub.add_parser("serve")
    args = p.parse_args()
    store = Store(settings.database_url)
    if args.cmd == "seed":
        seed_sample_corpus(store)
        engine = RetrievalEngine(store)
        print(f"Seeded. Documents={len(store.list_documents())} Chunks={len(engine.chunks)} Graph={engine.graph.stats()}")
        return
    engine = RetrievalEngine(store); agents = Agents(engine, store)
    if args.cmd == "query":
        st = agents.run(args.text, as_of=args.as_of)
        print(json.dumps(state_to_dict(st), indent=2, default=str))
    elif args.cmd == "eval":
        report = run_evaluation(engine, agents, limit=args.limit)
        store.save_evaluation(report)
        print(json.dumps(report["systems"], indent=2))
        print("Benchmark:", report["benchmark_size"], report["categories"])
    elif args.cmd == "demo":
        if not store.list_documents():
            seed_sample_corpus(store); engine.refresh()
        demos = [
            ("What is the latest policy for remote work days for Engineering?", None),
            ("How many days per week could Engineering employees work remotely in 2025?", "2025-06-01"),
            ("Is there a contradiction about password length between the Security Policy and Security Handbook?", None),
            ("What changed in annual leave between versions?", None),
            ("Who is the chief executive officer of the company?", None),
        ]
        for q, as_of in demos:
            st = agents.run(q, as_of=as_of)
            print(f"\nQ: {q}" + (f" (as of {as_of})" if as_of else ""))
            print(f"Strategy: {st.strategy} | Abstained: {st.abstained} | Retries: {st.retries}")
            print(f"A: {st.answer}")
    elif args.cmd == "serve":
        import uvicorn
        uvicorn.run("evidenceos.api:app", host="0.0.0.0", port=8000)

if __name__ == "__main__":
    main()
