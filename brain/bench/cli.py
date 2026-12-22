"""Entry point: python3 -m brain.bench {generate,status,build-store,run,arm-c,beam,overnight}.

Output is counts, categories, scores, costs and times only. Question text, reference
answers, model answers and keys are never printed.
"""

from __future__ import annotations

import argparse
import json
import sys

from . import crypto, questions
from .runner import Paths, build_store, generate, open_bundle, run


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="python3 -m brain.bench", description="Track 3 benchmark: Brain versus plain files.")
    ap.add_argument("--home", help="benchmark directory (default ~/.brain-benchmark)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate", help="create the corpus and the encrypted held-out questions (once)")
    g.add_argument("--force", action="store_true", help="replace an existing held-out set (breaks comparability with past runs)")
    g.add_argument("--programmes", type=int, default=10)
    sub.add_parser("status", help="show corpus size and question counts by category")
    b = sub.add_parser("build-store", help="build (or reuse) the separate benchmark Brain store")
    b.add_argument("--rebuild", action="store_true")
    r = sub.add_parser("run", help="answer every held-out question with both arms and judge blind")
    r.add_argument("--limit", type=int, help="only the first N questions (smoke test)")
    r.add_argument("--category", action="append", help="only these categories (repeatable)")
    r.add_argument("--dry-run", action="store_true", help="check setup and show the plan; no model calls")
    r.add_argument("--model", default="sonnet", help="answer model for both arms")
    r.add_argument("--judge-model", default="sonnet")
    r.add_argument("--workers", type=int, default=4)
    r.add_argument("--answer-budget", type=float, default=2.0, help="max USD per answer call")
    r.add_argument("--judge-budget", type=float, default=0.5, help="max USD per judge call")
    r.add_argument("--rebuild-store", action="store_true")
    r.add_argument("--no-repo-summary", action="store_true", help="do not write the scores-only summary into docs/evaluation/benchmark/")
    c = sub.add_parser("arm-c", help="three arms: Brain, plain files and Auto Ontology's pipeline (D-053), two judges (D-054)")
    c.add_argument("--setup", action="store_true", help="only create the auto_ontology_ref database and their schema")
    c.add_argument("--programme", help="slice: only this programme's transcript and questions naming it (smoke tests)")
    c.add_argument("--limit", type=int, default=3, help="questions (default 3; 0 for all)")
    c.add_argument("--max-docs", type=int, help="cap documents per transcript (smoke tests)")
    c.add_argument("--arms", default="A,B,C")
    c.add_argument("--judges", default="claude,codex")
    c.add_argument("--model", default="sonnet", help="answer model for every arm (Claude CLI)")
    c.add_argument("--judge-model", default="sonnet")
    c.add_argument("--codex-model", help="Codex judge model (default gpt-6.3-astra)")
    c.add_argument("--build-backend", default="claude", choices=["claude", "codex"], help="CLI that builds arm C's graph")
    c.add_argument("--build-model", help="model for arm C's graph build (default: the answer model)")
    c.add_argument("--no-verify", action="store_true")
    c.add_argument("--no-subject-agent", action="store_true")
    c.add_argument("--reuse-graph", action="store_true", help="answer from the graph already in auto_ontology_ref")
    c.add_argument("--dry-run", action="store_true")
    c.add_argument("--repo-summary", action="store_true")
    m = sub.add_parser("beam", help="BEAM (arXiv 2510.27246) for arm A (Brain) and arm C (Auto Ontology)")
    m.add_argument("action", choices=["fetch", "status", "run"])
    m.add_argument("--conversation", action="append", help="BEAM conversation id (repeatable)")
    m.add_argument("--ability", action="append", help="memory ability (repeatable)")
    m.add_argument("--limit", type=int)
    m.add_argument("--arms", default="A,C")
    m.add_argument("--judges", default="claude,codex")
    m.add_argument("--model", default="sonnet")
    m.add_argument("--judge-model", default="sonnet", help="Claude judge model")
    m.add_argument("--codex-model")
    m.add_argument("--build-model", help="model for arm C's graph build (default: the answer model)")
    m.add_argument("--no-verify", action="store_true", help="arm C graph build without their verify pass")
    m.add_argument("--no-subject-agent", action="store_true", help="arm C graph build without the agentic subject pass")
    m.add_argument("--no-question-pass", action="store_true", help="skip the second judge pass that shows the question")
    m.add_argument("--dry-run", action="store_true")
    o = sub.add_parser("overnight", help="store, arm C graph, full three-arm Track 3, full BEAM: unattended and resumable")
    o.add_argument("--dry-run", action="store_true", help="validate prerequisites (Postgres, extras, CLIs, shim, embeddings) and exit")
    o.add_argument("--fresh", action="store_true", help="start a new run instead of resuming the latest unfinished one")
    o.add_argument("--name", help="run name (default: the latest unfinished, else <today>-overnight)")
    o.add_argument("--model", default="sonnet", help="answer model for every arm (Claude CLI)")
    o.add_argument("--judge-model", default="sonnet")
    o.add_argument("--codex-model", help="Codex judge model (default gpt-6.3-astra)")
    o.add_argument("--build-backend", default="claude", choices=["claude", "codex"])
    o.add_argument("--build-model", help="model for arm C's graph builds (default: the answer model)")
    o.add_argument("--hashed-embeddings", action="store_true",
                   help="fallback: arm C gets the local hashed embedding instead of the neural fastembed model")
    o.add_argument("--workers", type=int, default=4)
    o.add_argument("--beam-build-workers", type=int, default=3, help="BEAM arm C graphs built in parallel")
    o.add_argument("--limit-cap-hours", type=float, default=12.0, help="most time spent waiting for usage limits")
    o.add_argument("--no-repo-summary", action="store_true")
    o.add_argument("--stages", help="comma-separated stages to run now (store,graph,track3,beam); default all. "
                                    "Run the rest later with the same --name.")
    a = ap.parse_args(argv)
    paths = Paths(a.home)
    ks = crypto.KeychainKeyStore()

    if a.cmd == "overnight":
        from . import overnight
        out = overnight.main(a.home, dry=a.dry_run, fresh=a.fresh, name=a.name, model=a.model, judge_model=a.judge_model,
                             codex_model=a.codex_model, build_backend=a.build_backend, build_model=a.build_model,
                             embeddings="hashed" if a.hashed_embeddings else "fastembed", workers=a.workers,
                             beam_build_workers=a.beam_build_workers, limit_cap_hours=a.limit_cap_hours,
                             repo_summary=not a.no_repo_summary,
                             stages=[s.strip() for s in a.stages.split(",")] if a.stages else None)
        json.dump(out, sys.stdout, indent=2)
        sys.stdout.write("\n")
        if out.get("status") in ("paused", "aborted", "failed"):
            sys.exit(3)
        return
    if a.cmd == "generate":
        out = generate(paths, ks, force=a.force, programmes=a.programmes)
    elif a.cmd == "status":
        man = json.loads((paths.home / "corpus-manifest.json").read_text()) if (paths.home / "corpus-manifest.json").exists() else {}
        out = {"home": str(paths.home), "documents": man.get("documents"), "words": man.get("words"), "bundle": paths.bundle.exists()}
        if paths.bundle.exists():
            bundle = open_bundle(paths, ks)
            out.update(questions=len(bundle["questions"]), categories=questions.category_counts(bundle["questions"]), created=bundle["created"])
    elif a.cmd == "build-store":
        out = build_store(paths, rebuild=a.rebuild)
    elif a.cmd == "arm-c":
        from . import arm_c
        if a.setup:
            out = arm_c.setup()
        else:
            res = arm_c.run(paths, ks, programme=a.programme, limit=a.limit or None, max_docs=a.max_docs, model=a.model,
                            judge_model=a.judge_model, codex_model=a.codex_model, build_backend=a.build_backend,
                            build_model=a.build_model, arms=tuple(a.arms.split(",")), judges=tuple(a.judges.split(",")),
                            verify=not a.no_verify, subject_agent=not a.no_subject_agent, reuse_graph=a.reuse_graph,
                            dry_run=a.dry_run, repo_summary=a.repo_summary)
            out = res if a.dry_run else {k: res.get(k) for k in ("stamp", "summary", "judge_agreement", "judge_cost_usd",
                                                                   "probe_cost_usd", "wall_seconds")}
            if not a.dry_run:
                mc = res["meter"].get("C") or {}
                out["arm_c"] = {k: mc.get(k) for k in ("build_cost_usd", "answer_cost_usd", "seconds", "ledger", "graph_valid")}
                out["results_file"] = str(paths.results / f"{res['stamp']}.json")
    elif a.cmd == "beam":
        from . import beam
        bp = beam.BeamPaths(a.home)
        if a.action == "fetch":
            out = beam.fetch(bp)
        elif a.action == "status":
            out = beam.status(bp)
        else:
            jm = {"claude": a.judge_model, "codex": a.codex_model}
            res = beam.run(bp, ks, arms=tuple(a.arms.split(",")), conversations=a.conversation, abilities=a.ability,
                           limit=a.limit, model=a.model, judges=tuple(a.judges.split(",")), judge_models=jm,
                           dry_run=a.dry_run, build_c={"model": a.build_model or a.model, "verify": not a.no_verify,
                                    "subject_agent": not a.no_subject_agent},
                           with_question_pass=not a.no_question_pass)
            out = res if a.dry_run else {k: res.get(k) for k in ("stamp", "summary", "judge_agreement", "answer_meter",
                                                                   "judge_meter", "unanswered", "wall_seconds")}
            if not a.dry_run:
                out["results_file"] = str(bp.results / f"{res['stamp']}.json")
    else:
        res = run(paths, ks, limit=a.limit, dry_run=a.dry_run, model=a.model, judge_model=a.judge_model, workers=a.workers,
                  answer_budget=a.answer_budget, judge_budget=a.judge_budget, rebuild_store=a.rebuild_store,
                  repo_summary=not a.no_repo_summary, categories=a.category)
        out = res if a.dry_run else {k: res[k] for k in ("stamp", "summary", "total_cost_usd", "wall_seconds") if k in res}
        if not a.dry_run:
            out["results_file"] = str(paths.results / f"{res['stamp']}.json")
            out["repo_summary"] = res.get("repo_summary")
    json.dump(out, sys.stdout, indent=2)
    sys.stdout.write("\n")
