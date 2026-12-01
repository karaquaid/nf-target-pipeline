#!/usr/bin/env python3
"""Phase 1b: which target claims rest on a combination result, not a monotherapy one.

Decided 2026-11-30 (Kara), alongside treating a regimen as a candidate row on
the drug side. The literature side has the same gap from the other direction:
a Phase 1b row says "target X is implicated in disease Y", and the evidence
behind it is often that an agent against X worked *in combination with*
something else. PARP1 is the worked example - its NF1 MPNST case is an
olaparib-plus-selumetinib result - and that was handled by prose in the plan
rather than by a column, so no other row got the same treatment.

This pass reads every Phase 1b row that carries mechanism text and records
whether the claim is a monotherapy result, a combination result, or both,
naming the agents and which one engages the target.

Two rules it keeps
------------------
Extraction is from the curated mechanism text; **verification is against the
complete article body**, retrieved as Europe PMC JATS with an NCBI efetch
fallback. That is Phase 1b's own route and the one ruled binding on 2026-11-17
after connector-extracted PMC text was shown to delete italicised gene symbols
from bodies. The connector is not used here.

A term-presence guard, as required of any verification pass: if a named
partner agent never appears in the retrieved body, a negative verdict against
that body is voided rather than acted on - the agent may have been deleted by
markup handling, or the body may be the wrong article. Such rows come back
`unverifiable_agent_absent_from_body` and keep their extracted mode, flagged.

Rows with no mechanism text cannot be read either way and are recorded as
`not_assessable_no_mechanism_text`, never as monotherapy by default.

Reads   phase-1b/data/phase1b-candidate-targets.csv
        phase-1b/data/phase1b-references.csv      (PMID -> PMC id)
Writes  phase-1b/data/phase1b-combination-claims.csv
        phase-1b/data/phase1b-combination-provenance.json

Run from the kernel, which supplies the LLM client:
    import phase1b_combination_claims as m; m.main(host)
"""
from __future__ import annotations

import json
import re
import time
import urllib.request
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "phase-1b" / "data"
# Article bodies are cached outside the repo: they are large and are not a
# deliverable. build/ is gitignored, as it is for the Phase 2 downloads.
BODY_CACHE = ROOT / "build" / "phase1b-combination-bodies"
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest"
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"

EXTRACT_SYSTEM = (
    "You read a curated one-sentence mechanism note from a drug-target review table "
    "and report whether the result it describes was obtained with a single agent or "
    "with agents given together. You report only what the note says. You never infer "
    "a combination from two agents merely being mentioned, and you never infer "
    "monotherapy from silence."
)

EXTRACT_TOOL = {
    "name": "record_mode",
    "description": "Record whether the mechanism note describes a monotherapy result, a combination result, or both.",
    "input_schema": {
        "type": "object",
        "properties": {
            "evidence_mode": {
                "type": "string",
                "enum": ["monotherapy", "combination", "both", "no_agent_described", "unclear"],
                "description": (
                    "monotherapy: the effect is attributed to one agent given alone. "
                    "combination: the effect is attributed to two or more agents given together, "
                    "including a sensitiser or an agent that enhances another. "
                    "both: the note reports a single-agent result AND a combination result. "
                    "no_agent_described: the note describes biology with no drug or compound. "
                    "unclear: an agent is named but the note does not say how it was given."
                ),
            },
            "agent_engaging_target": {
                "type": "string",
                "description": "The agent acting on the row's own target, verbatim from the note. Empty if none.",
            },
            "partner_agents": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Other agents given together with it, verbatim. Empty list if none.",
            },
            "claim_span": {
                "type": "string",
                "description": "The verbatim fragment of the note that carries the mode. <= 30 words.",
            },
            "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
        },
        "required": ["evidence_mode", "agent_engaging_target", "partner_agents", "claim_span", "confidence"],
    },
}

VERIFY_SYSTEM = (
    "You verify a combination claim against the complete body of a research article. "
    "You output JSON only. You never credit a claim the article does not itself demonstrate "
    "or explicitly assert; a result cited from another paper is not this paper's result."
)


def extract_prompt(row, mode_hint: str) -> str:
    return (
        f"Target: {row['gene_target']}\n"
        f"Disease: {row['disease']}\nManifestation: {row['manifestation']}\n\n"
        f"Mechanism note:\n{row['mechanism']}\n\n"
        "Record whether the result described was obtained with one agent alone, with agents "
        "given together, or both. The agent acting on the target above is the one to report as "
        "agent_engaging_target; anything given alongside it is a partner agent."
    )


def verify_prompt(row, body: str) -> str:
    partners = "; ".join(row["partner_agents_list"]) or "(none extracted)"
    return f"""Article full text (JATS XML, references removed) follows. Judge against the WHOLE article.

Claim under test: the article's result for {row['gene_target']} in {row['disease']} / {row['manifestation']} was obtained by giving {row['agent_engaging_target'] or 'the agent'} TOGETHER WITH: {partners}.

Return one JSON object:
- verdict: "combination_confirmed" if the article's supporting result for this target was obtained with those agents given together; "monotherapy_also_shown" if the article ALSO reports a single-agent result for the target's own agent; "monotherapy_only" if the article's result is single-agent and the combination is not its finding; "not_supported" if the article supports neither.
- single_agent_effect: <= 25 words on what the agent alone did in this article, verbatim where possible, else "".
- combination_effect: <= 25 words on what the combination did, else "".
- span: a verbatim fragment of the article (<= 40 words) carrying the verdict.

Return JSON: {{"verdict":"","single_agent_effect":"","combination_effect":"","span":""}}

FULL TEXT:
{body[:260000]}"""


def fetch_epmc(pmcid: str) -> str:
    """Phase 1b's own route: Europe PMC JATS, then NCBI efetch. Markup preserved.

    Cached on disk so a re-run of the verification stage costs no network and
    reads exactly the body the previous run judged."""
    pid = str(pmcid)
    BODY_CACHE.mkdir(parents=True, exist_ok=True)
    cached = BODY_CACHE / f"{pid}.xml"
    if cached.exists():
        return cached.read_text()
    for url in (
        f"{EPMC}/{pid}/fullTextXML",
        f"{EUTILS}/efetch.fcgi?db=pmc&rettype=xml&id={pid.replace('PMC', '')}",
    ):
        try:
            body = urllib.request.urlopen(url, timeout=60).read().decode("utf-8", "replace")
        except Exception:
            time.sleep(0.3)
            continue
        if body.count("<sec") >= 3 and len(body) > 8000:
            cleaned = re.sub(r"<back>.*?</back>", "", body, flags=re.S)
            cached.write_text(cleaned)
            return cleaned
    return ""


def named_in_body(term: str, body: str) -> bool:
    """Term-presence guard. Markup can split a name, so the check strips tags
    first and compares on alphanumerics only."""
    if not term:
        return False
    flat = re.sub(r"<[^>]+>", "", body)
    needle = re.sub(r"[^a-z0-9]", "", term.lower())
    hay = re.sub(r"[^a-z0-9]", "", flat.lower())
    return bool(needle) and needle in hay


def main(host=None) -> None:
    if host is None:  # pragma: no cover - resolved from the kernel namespace
        import builtins
        import __main__

        host = getattr(__main__, "host", None) or getattr(builtins, "host", None)
    if host is None or not hasattr(host, "llm"):
        raise SystemExit(
            "This script needs the kernel SDK. Run it as "
            "`import phase1b_combination_claims as m; m.main(host)`."
        )

    targets = pd.read_csv(DATA / "phase1b-candidate-targets.csv")
    refs = pd.read_csv(DATA / "phase1b-references.csv")
    pmid_to_pmc = {
        str(r.pmid): str(r.pmc).strip() for r in refs.itertuples() if pd.notna(getattr(r, "pmc", None))
    }

    has_text = targets["mechanism"].notna() & (targets["mechanism"].astype(str).str.strip() != "")
    work = targets[has_text].copy()

    # ---- stage 1: extraction from the curated note ------------------------
    reqs = [
        {
            "prompt": extract_prompt(r, ""),
            "system": EXTRACT_SYSTEM,
            "tools": [EXTRACT_TOOL],
            "tool_choice": {"type": "tool", "name": "record_mode"},
            "max_tokens": 600,
        }
        for _, r in work.iterrows()
    ]
    results = host.llm(reqs, max_concurrency=8)
    extracted = []
    for res in results:
        if "error" in res or not res.get("tool_use"):
            extracted.append(
                {
                    "evidence_mode": "extraction_failed",
                    "agent_engaging_target": "",
                    "partner_agents": [],
                    "claim_span": "",
                    "confidence": "",
                }
            )
            continue
        extracted.append(res["tool_use"]["input"])
    work = work.reset_index(drop=True)
    work["evidence_mode_extracted"] = [e["evidence_mode"] for e in extracted]
    work["agent_engaging_target"] = [e.get("agent_engaging_target", "") for e in extracted]
    work["partner_agents_list"] = [list(e.get("partner_agents") or []) for e in extracted]
    work["claim_span"] = [e.get("claim_span", "") for e in extracted]
    work["extraction_confidence"] = [e.get("confidence", "") for e in extracted]

    # ---- stage 2: verification against the complete body ------------------
    to_verify = work[work["evidence_mode_extracted"].isin({"combination", "both"})].copy()
    bodies: dict[str, str] = {}
    verify_rows, verify_reqs = [], []
    for _, r in to_verify.iterrows():
        pmids = [p.strip() for p in str(r["supporting_pmids"]).split(";") if p.strip()]
        body, used_pmid, route = "", "", "none"
        for p in pmids:
            pmc = pmid_to_pmc.get(p, "")
            if not pmc:
                continue
            if pmc not in bodies:
                bodies[pmc] = fetch_epmc(pmc)
            if bodies[pmc]:
                body, used_pmid, route = bodies[pmc], p, "europepmc_jats"
                break
        row = r.to_dict()
        row.update({"verification_pmid": used_pmid, "verification_route": route})
        if body:
            row["partner_named_in_body"] = all(
                named_in_body(a, body) for a in r["partner_agents_list"]
            ) if r["partner_agents_list"] else False
            verify_reqs.append(
                {
                    "prompt": verify_prompt(r, body),
                    "system": VERIFY_SYSTEM,
                    "model": host.reasoning_model(),
                    # Thinking is off and the budget is generous on purpose: with
                    # thinking left at the server default, a completion can spend
                    # its whole budget there and return empty text, which the
                    # first run of this script recorded as 31 silent
                    # `verification_failed` rows.
                    "thinking": {"type": "disabled"},
                    "max_tokens": 2000,
                }
            )
            row["_verify_index"] = len(verify_reqs) - 1
        else:
            row["partner_named_in_body"] = False
            row["_verify_index"] = -1
        verify_rows.append(row)

    verdicts = host.llm(verify_reqs, max_concurrency=6) if verify_reqs else []
    # One retry for any request that came back empty or truncated, so a
    # transport or budget failure is not recorded as a verification result.
    retry_idx = [
        i for i, v in enumerate(verdicts)
        if "error" in v or not str(v.get("text", "")).strip()
    ]
    if retry_idx:
        again = host.llm(
            [{**verify_reqs[i], "max_tokens": 3000} for i in retry_idx], max_concurrency=4
        )
        for slot, v in zip(retry_idx, again):
            verdicts[slot] = v
    stop_reasons = [str(v.get("stop_reason", "")) for v in verdicts]
    n_empty_after_retry = sum(
        1 for v in verdicts if "error" in v or not str(v.get("text", "")).strip()
    )
    for row in verify_rows:
        idx = row.pop("_verify_index")
        parsed = {}
        if idx >= 0 and idx < len(verdicts) and "error" not in verdicts[idx]:
            match = re.search(r"\{.*\}", verdicts[idx].get("text", ""), re.S)
            if match:
                try:
                    parsed = json.loads(match.group(0))
                except Exception:
                    parsed = {}
        verdict = parsed.get("verdict", "")
        if row["verification_route"] == "none":
            verdict_final = "unverifiable_no_full_text"
        elif not row["partner_named_in_body"] and verdict in {"not_supported", "monotherapy_only"}:
            # The guard: a negative verdict against a body that never names the
            # partner is voided, not acted on.
            verdict_final = "unverifiable_agent_absent_from_body"
        else:
            verdict_final = verdict or "verification_failed"
        row["verification_verdict"] = verdict_final
        row["single_agent_effect"] = parsed.get("single_agent_effect", "")
        row["combination_effect"] = parsed.get("combination_effect", "")
        row["verification_span"] = parsed.get("span", "")

    verified = pd.DataFrame(verify_rows)

    # ---- assemble ---------------------------------------------------------
    # Columns are merged on, never pre-created: a pre-created placeholder of
    # the same name collides with the merge (pandas suffixes both sides) and
    # the verification verdicts never reach the final column. That is exactly
    # what the first run of this script did.
    key = ["gene_target", "disease", "manifestation"]
    work["partner_agents"] = work["partner_agents_list"].map(lambda a: "; ".join(a))
    out = targets.merge(
        work[key + ["evidence_mode_extracted", "agent_engaging_target", "partner_agents",
                    "claim_span", "extraction_confidence"]],
        on=key, how="left",
    )
    out["evidence_mode_extracted"] = out["evidence_mode_extracted"].fillna(
        "not_assessable_no_mechanism_text"
    )
    verify_cols = ["verification_pmid", "verification_route", "partner_named_in_body",
                   "verification_verdict", "single_agent_effect", "combination_effect",
                   "verification_span"]
    if len(verified):
        verified["partner_agents"] = verified["partner_agents_list"].map(lambda a: "; ".join(a))
        out = out.merge(verified[key + verify_cols], on=key, how="left")
    for col in verify_cols:
        if col not in out.columns:
            out[col] = ""
        out[col] = out[col].fillna("")
    assert len(out) == len(targets), "assembly changed the row count"

    # The reported mode: verification outranks extraction where it spoke.
    def final_mode(r):
        v = str(r.get("verification_verdict", "") or "")
        if v == "combination_confirmed":
            return "combination"
        if v == "monotherapy_also_shown":
            return "both"
        if v == "monotherapy_only":
            return "monotherapy"
        if v == "not_supported":
            return "combination_claim_not_supported_by_body"
        return str(r["evidence_mode_extracted"])

    out["evidence_mode"] = out.apply(final_mode, axis=1)
    out["evidence_mode_basis"] = [
        "full_text_verified" if str(r.get("verification_verdict", "")) in
        {"combination_confirmed", "monotherapy_also_shown", "monotherapy_only", "not_supported"}
        else ("mechanism_note_only" if r["evidence_mode_extracted"] != "not_assessable_no_mechanism_text"
              else "no_mechanism_text")
        for _, r in out.iterrows()
    ]

    cols = key + [
        "constituent_genes", "label_type", "evidence_tier", "supporting_pmids",
        "evidence_mode", "evidence_mode_basis", "evidence_mode_extracted",
        "agent_engaging_target", "partner_agents", "claim_span", "extraction_confidence",
        "verification_pmid", "verification_route", "partner_named_in_body",
        "verification_verdict", "single_agent_effect", "combination_effect", "verification_span",
    ]
    out[[c for c in cols if c in out.columns]].to_csv(
        DATA / "phase1b-combination-claims.csv", index=False
    )

    prov = {
        "built": str(date.today()),
        "script": "phase-1b/scripts/phase1b_combination_claims.py",
        "retrieval": {
            "route": "Europe PMC fullTextXML, NCBI efetch fallback",
            "connector_used": False,
            "reason": "binding ruling 2026-11-17: connector PMC extraction deletes italicised symbols",
            "bodies_retrieved": int(sum(1 for b in bodies.values() if b)),
            "bodies_attempted": int(len(bodies)),
        },
        "counts": {
            "rows_total": int(len(targets)),
            "rows_with_mechanism_text": int(len(work)),
            "extracted_mode": work["evidence_mode_extracted"].value_counts().to_dict(),
            "rows_sent_for_verification": int(len(verify_rows)),
            "verification_calls_empty_after_retry": int(n_empty_after_retry) if verify_reqs else 0,
            "verification_stop_reasons": (
                pd.Series(stop_reasons).value_counts().to_dict() if verify_reqs else {}
            ),
            "verification_verdicts": (
                verified["verification_verdict"].value_counts().to_dict() if len(verified) else {}
            ),
            "final_mode": out["evidence_mode"].value_counts().to_dict(),
        },
    }
    (DATA / "phase1b-combination-provenance.json").write_text(json.dumps(prov, indent=2) + "\n")
    print(json.dumps(prov["counts"], indent=2))


if __name__ == "__main__":  # pragma: no cover
    main()
