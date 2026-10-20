# ruff: noqa: E501
"""Build 'Analysis-01-Pain-Point-Prioritisation.docx' for Project Shironeko.

Re-scores the 19 pain points from Brainstorm 01 with effect-if-solved as the primary
criterion, shows the transition from an unbiased (evidence-only) ranking to a biased
(constraints-and-preferences) ranking, and segregates the results into tiers after
checking each solution route against six requirements.

Run with the project venv, from anywhere:
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/scripts/documents/build_analysis_01.py"
"""

from __future__ import annotations

import sys
from pathlib import Path

from shironeko.docstyle import GREY, NAVY, Doc
from shironeko.paths import PROJECT_ROOT

# Analysis 01 re-scores Brainstorm 01's pain points and ideas, so it reads them from that
# generator, which sits beside this one.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_brainstorm_01 import B2B_PAIN, B2C_PAIN, IDEAS  # noqa: E402  (path set above)

OUT = PROJECT_ROOT / "docs" / "topic-choice" / "Analysis-01-Pain-Point-Prioritisation.docx"

PAIN_NAMES = {p[0]: p[1] for p in B2B_PAIN + B2C_PAIN}
IDEA_NAMES = {i[0]: i[1] for i in IDEAS}

# --------------------------------------------------------------------------- scoring data

# Effect-if-solved (UNBIASED). Sub-scores 1-5. Weights sum to 100.
EFFECT_WEIGHTS = {"Magnitude": 30, "Breadth": 15, "Addressable": 30, "Evidence": 15, "Speed": 10}

# pid: (magnitude, breadth, addressable, evidence, speed, rationale)
EFFECT = {
    "B2B-1": (
        4,
        5,
        3,
        4,
        3,
        "Stalls are where Gartner says most pipeline dies, but no dollar figure in the sources. Every B2B seller is exposed. Prediction times the intervention; resolving the conflict is human work. Gartner, May 2025 (own site). Effect visible within a sales cycle.",
    ),
    "B2B-2": (
        4,
        4,
        2,
        4,
        2,
        "60% regret feeds churn at renewal. Specific to technology buying. Regret comes from expectation mismatch and onboarding; ML can warn, not fix. Gartner 2022-23, n=1,503 (own site). Effect shows only at renewal, a year or more out.",
    ),
    "B2B-3": (
        3,
        4,
        4,
        4,
        4,
        "An efficiency and trust cost that no source prices. Affects the majority of buyers who now use AI research. Retrieval with citations addresses the validation need directly. Gartner, May 2026 (own site). Immediate, per interaction.",
    ),
    "B2B-4": (
        4,
        4,
        2,
        4,
        2,
        "67% prefer rep-free and regret 1.65x more when they get it. Needs catalogue and outcome data that do not exist publicly; causation unclear. Gartner 2025-26 (own site). Slow to show.",
    ),
    "B2B-5": (
        4,
        5,
        3,
        5,
        4,
        "60% of seller time is non-selling; overwhelmed sellers are 45% less likely to hit quota. Every sales organisation. Lead scoring reallocates time but does not remove admin load. Salesforce 7th edition, Feb 2026 (verified). Effect within weeks.",
    ),
    "B2B-6": (
        3,
        5,
        4,
        5,
        3,
        "Planning quality; hard to price from the sources. Universal need. Forecasting is a core ML task. Salesforce 2026 (verified). Effect over quarters.",
    ),
    "B2B-7": (
        5,
        5,
        4,
        5,
        4,
        "43-51% of B2B credit sales overdue and 5-8% written off. Every business that extends credit. Prioritised collections can recover a meaningful share, though ML cannot make customers solvent. Atradius, Sep 2025 (verified). Effect within one invoice cycle.",
    ),
    "B2B-8": (
        3,
        4,
        4,
        5,
        3,
        "3.22% annual churn: compounding, but smaller than consumer churn. Subscription businesses. Mature ML problem with proven interventions. Recurly, Jul 2026 (verified). Effect over quarters.",
    ),
    "B2B-9": (
        5,
        3,
        4,
        2,
        3,
        "USD 1.4 trillion a year at 11% of revenue is the largest number found. Asset-heavy industries only. Predictive maintenance is the canonical ML success where sensors exist. Evidence is Secondary: the Siemens page was unreadable and figures came via coverage. Months to install and trust.",
    ),
    "B2B-10": (
        4,
        5,
        4,
        4,
        4,
        "Service cost and customer experience: 26% of reps lack context, only 46% of time is with customers. Every service organisation. Triage, retrieval and summaries directly supply the missing context. Salesforce (verified; edition unstated). Immediate per ticket.",
    ),
    "B2C-1": (
        5,
        5,
        3,
        5,
        5,
        "70.22% abandonment and USD 260 billion recoverable. All of e-commerce. Baymard attributes recovery to checkout design; ML targets a slice on top of that, and the 42% 'just browsing' is unrecoverable. Baymard, 50 studies, Sep 2025 (verified). Real time.",
    ),
    "B2C-2": (
        5,
        4,
        3,
        5,
        3,
        "USD 849.9 billion returned; 19.3% of online sales; 9% fraudulent. Retail. Prediction informs sizing, policy and fraud handling but cannot prevent most returns. NRF, Oct 2025 (verified). Effect over the order-to-return cycle.",
    ),
    "B2C-3": (
        5,
        5,
        2,
        4,
        2,
        "52% leave over product or service experience: the root cause of consumer churn. Everyone. ML can surface the drivers from text; fixing the product is human work. PwC 2025 (own site). Effect over product cycles.",
    ),
    "B2C-4": (
        4,
        5,
        3,
        5,
        4,
        "85% of leaders say unresolved issues lose customers; 95% expect explanations of AI decisions. Everyone. An explanation layer and faster triage address part of it. Zendesk CX Trends 2026 (verified). Effect per interaction.",
    ),
    "B2C-5": (
        4,
        5,
        4,
        4,
        4,
        "56% repeat themselves and 74% are frustrated by it. Everyone. Identity resolution and handoff summaries attack the cause, not the symptom. Salesforce and Zendesk (verified). Effect per interaction.",
    ),
    "B2C-6": (
        4,
        5,
        4,
        3,
        4,
        "Personalisation leaders earn 40% more from it (correlational); 53% have been harmed by clumsy versions. Everyone. Recommenders are ML-native and guardrails are buildable. McKinsey 2021 and Gartner 2025 (both own site; older). Effect per session.",
    ),
    "B2C-7": (
        4,
        4,
        4,
        5,
        3,
        "4-5% annual churn with roughly a third involuntary. Subscription businesses. Mature ML problem. Recurly, Jul 2026 (verified). Effect over quarters.",
    ),
    "B2C-8": (
        5,
        4,
        5,
        4,
        5,
        "USD 33.41 billion lost in 2024, USD 41 billion projected by 2030. Payments industry. Real-time classification is the canonical ML deployment. Nilson Report (own site). Milliseconds.",
    ),
    "B2C-9": (
        3,
        3,
        4,
        4,
        4,
        "23% no-show rate and USD 196 per miss: large in aggregate, modest per clinic. Healthcare. Prediction plus reminders or overbooking demonstrably reduce no-shows. Peer-reviewed 2018; cost figure from 2008. Effect within days.",
    ),
}

# Feasibility and preference (THE BIAS). Sub-scores 1-5. Weights sum to 100.
FEAS_WEIGHTS = {"Data": 25, "CPU": 15, "Effort": 20, "Evaluable": 25, "Differentiation": 15}

# pid: (route, data, cpu, effort(5 = low), evaluable, differentiation, rationale)
FEAS = {
    "B2B-1": (
        "I-03",
        3,
        5,
        3,
        4,
        5,
        "Maven CRM data has stages and dates but not the engagement signals that matter; tabular; a stall label must be derived; almost no open work on stall specifically.",
    ),
    "B2B-2": (
        "I-04",
        1,
        4,
        1,
        1,
        5,
        "No public data with regret labels; nothing to evaluate against; months of synthetic scaffolding.",
    ),
    "B2B-3": (
        "I-07",
        4,
        4,
        3,
        3,
        3,
        "Public documentation and MS MARCO/BEIR for retrieval; embeddings run fine on CPU; retrieval quality is measurable, buyer trust is not.",
    ),
    "B2B-4": ("I-04", 1, 4, 1, 1, 5, "Same data void as B2B-2."),
    "B2B-5": (
        "I-19",
        4,
        5,
        5,
        5,
        2,
        "Kaggle Lead Scoring (9,240 leads, conversion labels); trains in seconds; common tutorial topic.",
    ),
    "B2B-6": (
        "I-17",
        3,
        5,
        3,
        5,
        4,
        "Pipeline data is thin (Maven); closed outcomes give clean evaluation; calibration work is uncommon in open projects.",
    ),
    "B2B-7": (
        "I-11",
        3,
        5,
        4,
        5,
        5,
        "IBM late-payment histories (2,466 invoices, labelled) are small but real and easy to augment; days-late labels give exact evaluation; very few open projects.",
    ),
    "B2B-8": (
        "I-12",
        3,
        5,
        5,
        5,
        2,
        "Public churn sets are consumer (Telco, KKBox); B2B-specific data absent; otherwise the easiest problem on the list.",
    ),
    "B2B-9": (
        "I-15",
        5,
        4,
        3,
        5,
        3,
        "NASA C-MAPSS and AI4I 2020 are excellent; small sequence models train on CPU; RUL labels are exact; well-covered but not saturated.",
    ),
    "B2B-10": (
        "I-05",
        5,
        4,
        4,
        5,
        2,
        "Bitext (27k) and ticket datasets with intent labels; TF-IDF baseline in minutes, DistilBERT in hours; crowded.",
    ),
    "B2C-1": (
        "I-01",
        5,
        5,
        5,
        4,
        2,
        "UCI sessions and Retailrocket; trains in seconds; prediction quality is measurable offline, intervention uplift is not; crowded.",
    ),
    "B2C-2": (
        "I-09",
        4,
        5,
        4,
        3,
        4,
        "Online Retail II records cancellations rather than post-delivery returns, so the label needs care; comparatively few open projects.",
    ),
    "B2C-3": (
        "I-20",
        5,
        4,
        3,
        3,
        3,
        "Amazon Reviews 2023 and Yelp; small models fine on CPU; aspect labels need hand-labelling.",
    ),
    "B2C-4": (
        "I-22",
        4,
        5,
        4,
        2,
        3,
        "Uses the host project's data; SHAP is instant; explanation quality is subjective and needs a rubric.",
    ),
    "B2C-5": (
        "I-08",
        4,
        5,
        3,
        4,
        4,
        "FEBRL and DeepMatcher benchmarks with match labels; tabular; less visual as a demo; under-explored.",
    ),
    "B2C-6": (
        "I-21",
        5,
        4,
        3,
        3,
        3,
        "MovieLens and Retailrocket; implicit-feedback models train on CPU; 'regret' and 'creepiness' cannot be measured offline.",
    ),
    "B2C-7": (
        "I-12",
        5,
        5,
        5,
        5,
        2,
        "KKBox (~970k users with payment status) is ideal for the involuntary split; trains fast; crowded.",
    ),
    "B2C-8": (
        "I-14",
        5,
        5,
        4,
        5,
        1,
        "Three strong public datasets; instant training; exact labels; the most crowded topic in applied ML.",
    ),
    "B2C-9": (
        "I-18",
        5,
        5,
        5,
        5,
        2,
        "110,527 labelled appointments; trains in seconds; policy layer simulates offline; well-known dataset.",
    ),
}

REQ_NAMES = {
    "R1": "Labelled public data at prototype scale",
    "R2": "Runs on CPU within reason",
    "R3": "Evaluable offline against ground truth",
    "R4": "No regulatory or ethical blocker for a prototype",
    "R5": "Effect demonstrable offline (no live A/B needed to show value)",
    "R6": "Domain knowledge learnable from public material",
}

# pid: {"route": idea, "reqs": {R: (status, note)}, "secondary": [(idea, gap)], "unlock": text}
REQS = {
    "B2B-1": {
        "route": "I-03",
        "reqs": {
            "R1": ("Partial", "Maven CRM: stages and dates, no engagement signals"),
            "R2": ("Met", ""),
            "R3": ("Partial", "won/lost present; 'stalled' must be derived"),
            "R4": ("Met", ""),
            "R5": ("Met", "backtest on history"),
            "R6": ("Met", ""),
        },
        "secondary": [("I-17", "same engagement-data gap")],
        "unlock": "Any real CRM export with activity logs, or a sales-team partner.",
    },
    "B2B-2": {
        "route": "I-04",
        "reqs": {
            "R1": ("Unmet", "no public data with regret labels"),
            "R2": ("Met", ""),
            "R3": ("Unmet", "nothing to evaluate against"),
            "R4": ("Met", ""),
            "R5": ("Unmet", ""),
            "R6": ("Partial", ""),
        },
        "secondary": [],
        "unlock": "A vendor partner sharing onboarding, usage and renewal outcomes.",
    },
    "B2B-3": {
        "route": "I-07",
        "reqs": {
            "R1": ("Met", "public docs; MS MARCO / BEIR"),
            "R2": ("Met", ""),
            "R3": ("Partial", "retrieval quality measurable; buyer trust not"),
            "R4": ("Met", ""),
            "R5": ("Met", ""),
            "R6": ("Met", ""),
        },
        "secondary": [("I-22", "explanation layer strengthens the trust case")],
        "unlock": "A user study measuring validation-seeking before and after.",
    },
    "B2B-4": {
        "route": "I-04",
        "reqs": {
            "R1": ("Unmet", "no catalogue or outcome data"),
            "R2": ("Met", ""),
            "R3": ("Unmet", ""),
            "R4": ("Met", ""),
            "R5": ("Unmet", ""),
            "R6": ("Partial", ""),
        },
        "secondary": [],
        "unlock": "Same as B2B-2.",
    },
    "B2B-5": {
        "route": "I-19",
        "reqs": {
            "R1": ("Met", "Lead Scoring: 9,240 leads, conversion labels"),
            "R2": ("Met", ""),
            "R3": ("Met", ""),
            "R4": ("Met", ""),
            "R5": ("Met", ""),
            "R6": ("Met", ""),
        },
        "secondary": [],
        "unlock": "None needed.",
    },
    "B2B-6": {
        "route": "I-17",
        "reqs": {
            "R1": ("Partial", "Maven opportunities; thin"),
            "R2": ("Met", ""),
            "R3": ("Met", "closed outcomes"),
            "R4": ("Met", ""),
            "R5": ("Met", ""),
            "R6": ("Met", ""),
        },
        "secondary": [
            (
                "I-16",
                "demand forecasting: all requirements met, but it solves the neighbouring demand problem rather than revenue",
            )
        ],
        "unlock": "Pipeline snapshots over time (weekly CRM exports).",
    },
    "B2B-7": {
        "route": "I-11",
        "reqs": {
            "R1": ("Partial", "IBM 2,466 invoices, labelled; small, augment synthetically"),
            "R2": ("Met", ""),
            "R3": ("Met", "paid-late and days-late labels"),
            "R4": ("Met", ""),
            "R5": ("Met", "rank recovery offline"),
            "R6": ("Met", ""),
        },
        "secondary": [],
        "unlock": "A larger accounts-receivable ledger would strengthen generalisation; not required to start.",
    },
    "B2B-8": {
        "route": "I-12",
        "reqs": {
            "R1": ("Partial", "public churn sets are consumer; B2B-specific absent"),
            "R2": ("Met", ""),
            "R3": ("Met", ""),
            "R4": ("Met", ""),
            "R5": ("Met", ""),
            "R6": ("Met", ""),
        },
        "secondary": [],
        "unlock": "A B2B subscription export.",
    },
    "B2B-9": {
        "route": "I-15",
        "reqs": {
            "R1": ("Met", "C-MAPSS, AI4I 2020"),
            "R2": ("Met", "small sequence models fine"),
            "R3": ("Met", "RUL labels"),
            "R4": ("Met", ""),
            "R5": ("Met", ""),
            "R6": ("Partial", "machinery domain; learnable"),
        },
        "secondary": [],
        "unlock": "Verify the Siemens figures at source; an industrial partner for real sensor data.",
    },
    "B2B-10": {
        "route": "I-05",
        "reqs": {
            "R1": ("Met", "Bitext 27k; tickets 8,469"),
            "R2": ("Met", "TF-IDF to DistilBERT"),
            "R3": ("Met", "intent labels"),
            "R4": ("Met", ""),
            "R5": ("Met", ""),
            "R6": ("Met", ""),
        },
        "secondary": [
            (
                "I-06",
                "summaries: CPU fine-tuning slow (R2 partial), quality subjective (R3 partial)",
            ),
            ("I-07", "retrieval: fully feasible; see B2B-3"),
        ],
        "unlock": "None needed for triage.",
    },
    "B2C-1": {
        "route": "I-01",
        "reqs": {
            "R1": ("Met", "UCI 12,330 sessions; Retailrocket"),
            "R2": ("Met", ""),
            "R3": ("Met", "purchase labels"),
            "R4": ("Met", ""),
            "R5": (
                "Partial",
                "intervention uplift needs a live A/B; prediction quality is fine offline",
            ),
            "R6": ("Met", ""),
        },
        "secondary": [("I-02", "friction attribution: no public reason labels (R1 unmet)")],
        "unlock": "Funnel logs with abandonment reasons would unlock I-02.",
    },
    "B2C-2": {
        "route": "I-09",
        "reqs": {
            "R1": ("Partial", "Online Retail II: cancellations, not post-delivery returns"),
            "R2": ("Met", ""),
            "R3": ("Partial", "label definition"),
            "R4": ("Met", ""),
            "R5": ("Met", ""),
            "R6": ("Met", ""),
        },
        "secondary": [("I-10", "return fraud: no fraud labels (R3 unmet)")],
        "unlock": "A dataset with post-delivery returns, most likely a retailer partner.",
    },
    "B2C-3": {
        "route": "I-20",
        "reqs": {
            "R1": ("Met", "Amazon Reviews 2023; Yelp"),
            "R2": ("Met", ""),
            "R3": ("Partial", "aspect labels need hand-labelling"),
            "R4": ("Met", ""),
            "R5": ("Met", ""),
            "R6": ("Met", ""),
        },
        "secondary": [],
        "unlock": "A few hundred hand-labelled reviews.",
    },
    "B2C-4": {
        "route": "I-22",
        "reqs": {
            "R1": ("Met", "the host project's data"),
            "R2": ("Met", ""),
            "R3": ("Partial", "explanation quality is subjective; needs a rubric"),
            "R4": ("Met", ""),
            "R5": ("Met", ""),
            "R6": ("Met", ""),
        },
        "secondary": [("I-05", "faster triage addresses the speed half")],
        "unlock": "An explanation-quality rubric. Note: this is a component to attach to the chosen project, not a project.",
    },
    "B2C-5": {
        "route": "I-08",
        "reqs": {
            "R1": ("Met", "FEBRL; DeepMatcher benchmarks"),
            "R2": ("Met", ""),
            "R3": ("Met", "match labels"),
            "R4": ("Met", ""),
            "R5": ("Met", ""),
            "R6": ("Met", ""),
        },
        "secondary": [("I-06", "handoff summaries: R2 and R3 partial on CPU")],
        "unlock": "None needed for identity resolution.",
    },
    "B2C-6": {
        "route": "I-21",
        "reqs": {
            "R1": ("Met", "MovieLens; Retailrocket"),
            "R2": ("Met", ""),
            "R3": ("Partial", "regret and creepiness not measurable offline"),
            "R4": ("Partial", "personal-data ethics at deployment"),
            "R5": ("Partial", "guardrail value needs a user study"),
            "R6": ("Met", ""),
        },
        "secondary": [],
        "unlock": "A user study with consented data.",
    },
    "B2C-7": {
        "route": "I-12",
        "reqs": {
            "R1": ("Met", "KKBox ~970k users with payment status"),
            "R2": ("Met", ""),
            "R3": ("Met", ""),
            "R4": ("Met", ""),
            "R5": ("Met", ""),
            "R6": ("Met", ""),
        },
        "secondary": [("I-13", "dunning optimiser: data essentially unavailable")],
        "unlock": "None needed.",
    },
    "B2C-8": {
        "route": "I-14",
        "reqs": {
            "R1": ("Met", "Kaggle CC fraud; IEEE-CIS; PaySim"),
            "R2": ("Met", ""),
            "R3": ("Met", ""),
            "R4": ("Partial", "regulated at deployment; prototype is fine"),
            "R5": ("Met", ""),
            "R6": ("Met", ""),
        },
        "secondary": [],
        "unlock": "None needed. The constraint is differentiation, not feasibility.",
    },
    "B2C-9": {
        "route": "I-18",
        "reqs": {
            "R1": ("Met", "110,527 appointments"),
            "R2": ("Met", ""),
            "R3": ("Met", ""),
            "R4": ("Partial", "de-identified public data is fine; deployment means PHI"),
            "R5": ("Met", "policy simulation offline"),
            "R6": ("Met", ""),
        },
        "secondary": [],
        "unlock": "Not a requirement gap: the effect score is below the bar. A larger cost case (multi-clinic aggregate) would raise it.",
    },
}

BRAINSTORM_SHORTLIST = ["I-09", "I-11", "I-03", "I-01", "I-12", "I-18"]

# --------------------------------------------------------------------------- computation


def weighted(sub: tuple[int, ...], weights: dict[str, int]) -> float:
    return round(sum(w * (s / 5) for s, w in zip(sub, weights.values(), strict=True)), 1)


def effect_score(pid: str) -> float:
    return weighted(EFFECT[pid][:5], EFFECT_WEIGHTS)


def feas_score(pid: str) -> float:
    return weighted(FEAS[pid][1:6], FEAS_WEIGHTS)


def blend(pid: str, w: float) -> float:
    return round((1 - w) * effect_score(pid) + w * feas_score(pid), 1)


def ranks(scores: dict[str, float]) -> dict[str, int]:
    """Competition ranking: ties share the higher rank."""
    ordered = sorted(scores.items(), key=lambda kv: -kv[1])
    out: dict[str, int] = {}
    for pid, sc in ordered:
        out[pid] = 1 + sum(1 for _, other in ordered if other > sc)
    return out


def req_counts(pid: str) -> tuple[int, int]:
    statuses = [s for s, _ in REQS[pid]["reqs"].values()]
    return statuses.count("Unmet"), statuses.count("Partial")


def tier(pid: str) -> tuple[str, str]:
    """Returns (tier, binding reason)."""
    eff = effect_score(pid)
    unmet, partial = req_counts(pid)
    r = REQS[pid]["reqs"]
    if eff < 70 or r["R1"][0] == "Unmet" or r["R3"][0] == "Unmet":
        return "Deferred", "No usable data or evaluation route" if unmet else "Effect below 70"
    if eff >= 80 and unmet == 0 and partial <= 1:
        return (
            "Primary P1" if eff >= 85 else "Primary P2"
        ), "Effect at or above 80; requirements met"
    if eff < 80:
        if pid == "B2B-9":
            return "Secondary", "Evidence gap: effect score held down by Secondary-status source"
        return "Secondary", "Effect below the 80 bar"
    gaps = [k for k, (s, _) in r.items() if s != "Met"]
    return "Secondary", "Requirement gap: " + ", ".join(gaps)


PIDS = list(EFFECT.keys())
EFF = {p: effect_score(p) for p in PIDS}
FEA = {p: feas_score(p) for p in PIDS}
BLEND_W = [0.0, 0.25, 0.5, 0.75]
BLENDS = {w: {p: blend(p, w) for p in PIDS} for w in BLEND_W}
RANKS = {w: ranks(BLENDS[w]) for w in BLEND_W}
TIERS = {p: tier(p) for p in PIDS}

# --------------------------------------------------------------------------- build


def status_word(s: str) -> str:
    return {"Met": "Met", "Partial": "Partial", "Unmet": "UNMET"}[s]


def build() -> None:
    doc = Doc(footer_label="Analysis 01")

    # ---------------- title block
    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Prioritisation Analysis 01", bold=True, size=24, color=NAVY, after=2)
    doc.p(
        "Effect-if-Solved Ranking, the Unbiased-to-Biased Transition, and Tiered Pain-Point Scores",
        size=14,
        color=NAVY,
        after=14,
    )
    doc.kv_table(
        [
            ("Date", "18 September 2026"),
            (
                "Builds on",
                "Brainstorm 01 (Pain Points and ML Project Ideas). All figures and source tags [S#] refer to that document's Section 11. This analysis imports its data directly so the two cannot drift.",
            ),
            (
                "What changed",
                "Brainstorm 01 scored ideas with five equal-weight criteria. This analysis scores pain points, puts the effect of solving them first, separates evidence from our situation, and only then applies solution requirements to assign tiers.",
            ),
            ("Status", "Draft for decision. The tiers are a recommendation; the owner chooses."),
            ("Prepared by", "Claude, for review by the project owner."),
        ]
    )

    doc.h2("Contents")
    doc.numbered(
        [
            "Purpose and the three questions this answers",
            "Method: two scores, one dial, six requirements, four tiers",
            "Unbiased analysis: ranking by effect if solved",
            "Biased analysis: ranking after constraints and preferences",
            "The transition: what moves, and why",
            "Segregated results: Primary, Secondary, Deferred",
            "Detailed pain-point score cards",
            "What this changes versus the Brainstorm 01 shortlist",
            "Recommendation and the owner's decision",
            "Appendix A: Bias register",
            "Appendix B: Full score matrices",
        ]
    )
    doc.page_break()

    # ---------------- 1 purpose
    doc.h1("1. Purpose and the three questions this answers")
    doc.p(
        "Brainstorm 01 produced nineteen evidenced pain points and twenty-two ideas, scored with five criteria of equal weight. Equal weights hide a choice: they treat 'this is easy for us' as worth exactly as much as 'this matters'. This analysis separates the two and puts what matters first."
    )
    doc.p("It answers three questions in order:")
    doc.numbered(
        [
            (
                "If we solved it, how much would it matter? ",
                "An effect-if-solved score built only from the evidence, with no reference to what we can build. This is the unbiased ranking.",
            ),
            (
                "What changes once our situation is applied? ",
                "A second score for feasibility and stated preferences, blended in gradually. Watching the ranking move as the blend changes is the transition; the end state is the biased ranking.",
            ),
            (
                "Which pain points are ready now, and which are waiting on something? ",
                "Each pain point's best solution route is checked against six requirements. Those with high effect and met requirements are Primary; those with a named gap, or an effect below the bar, are Secondary with the gap stated; two are Deferred.",
            ),
        ]
    )
    doc.callout(
        "'Biased' here means deliberately weighted toward this project's constraints and preferences, and every such weight is declared in Appendix A. 'Unbiased' means free of those weights; it is not free of judgement. The one judgement it still contains, how much of each problem a prediction can actually move, is scored explicitly so it can be argued with.",
        label="Terms",
    )

    # ---------------- 2 method
    doc.h1("2. Method: two scores, one dial, six requirements, four tiers")
    doc.h2("2.1 Effect-if-solved score (unbiased)")
    doc.p(
        "Five sub-scores from 1 to 5, weighted to 100. The two 30-point criteria carry the meaning: how big the problem is, and how much of it a prediction could remove."
    )
    doc.table(
        ["Criterion", "Weight", "What earns a 5", "What earns a 1"],
        [
            [
                "Magnitude",
                "30",
                "Money at stake is enormous and documented (USD 100B+ or half of all transactions affected).",
                "Cost is real but unpriced by any source.",
            ],
            [
                "Breadth",
                "15",
                "Every organisation in both markets is exposed.",
                "One vertical, one function.",
            ],
            [
                "Addressable by ML",
                "30",
                "A prediction is the decision (fraud, maintenance): solving the model solves the problem.",
                "The model can only describe a problem whose fix is human (product quality, buying-group politics).",
            ],
            [
                "Evidence strength",
                "15",
                "Verified on the source's own page, 2025-26, independent organisation, sample stated.",
                "Secondary status or pre-2022 with no sample.",
            ],
            [
                "Speed of effect",
                "10",
                "Real time: the decision changes within the session or transaction.",
                "Shows only after a renewal or product cycle.",
            ],
        ],
        [3.2, 1.4, 6.4, 6.0],
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.h2("2.2 Feasibility and preference score (the bias)")
    doc.p(
        "Five sub-scores from 1 to 5, weighted to 100. Four are situational constraints; the fifth, differentiation, is a preference and is flagged as one. Each pain point is scored against its best solution route (the idea from Brainstorm 01 that satisfies the most requirements)."
    )
    doc.table(
        ["Criterion", "Weight", "Nature", "What earns a 5"],
        [
            [
                "Public data",
                "25",
                "Constraint",
                "A well-known labelled dataset at 10k+ rows, or several.",
            ],
            [
                "CPU-only fit",
                "15",
                "Constraint",
                "Tabular or small models; trains in seconds to minutes.",
            ],
            [
                "Solo build effort",
                "20",
                "Constraint (inverted)",
                "A working result in one to two weeks.",
            ],
            [
                "Evaluable offline",
                "25",
                "Constraint",
                "Ground-truth labels let us prove it works without a partner or a live test.",
            ],
            [
                "Differentiation",
                "15",
                "Preference",
                "Little open work exists; a portfolio would stand out.",
            ],
        ],
        [3.2, 1.4, 3.6, 8.8],
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.h2("2.3 The dial: from unbiased to biased")
    doc.p(
        "Blended score = (1 - w) x Effect + w x Feasibility. At w = 0 the ranking is unbiased. At w = 0.5 it is the biased ranking used for tiering. Section 5 also shows w = 0.25 and 0.75 so the reader can see which positions are stable and which are artefacts of the weight chosen. The 0.5 is itself a choice and is listed in the bias register."
    )
    doc.h2("2.4 Six solution requirements")
    doc.p(
        "Applied after the scoring, to each pain point's best route, with a status of Met, Partial or Unmet:"
    )
    doc.table(
        ["ID", "Requirement", "Why it is a requirement"],
        [
            [
                "R1",
                REQ_NAMES["R1"],
                "Without it there is nothing to train on and the idea is a moonshot until a partner appears.",
            ],
            [
                "R2",
                REQ_NAMES["R2"],
                "The machine has no GPU; an approach that needs one cannot be iterated here.",
            ],
            ["R3", REQ_NAMES["R3"], "If we cannot measure it, we cannot claim it works."],
            [
                "R4",
                REQ_NAMES["R4"],
                "Health, credit and personal data carry obligations; a prototype on public de-identified data is fine, but the path to deployment must be visible.",
            ],
            [
                "R5",
                REQ_NAMES["R5"],
                "Some value (intervention uplift) can only be shown in a live test we cannot run.",
            ],
            [
                "R6",
                REQ_NAMES["R6"],
                "A solo builder must be able to learn the domain from public material.",
            ],
        ],
        [1.2, 6.8, 9.0],
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.h2("2.5 Tier rules")
    doc.bullets(
        [
            ("Primary P1: ", "effect at or above 85, no Unmet requirement, at most one Partial."),
            ("Primary P2: ", "effect 80 to 84.9, no Unmet, at most one Partial."),
            (
                "Secondary: ",
                "everything else with effect at or above 70 and both R1 and R3 at least Partial. Each carries its binding constraint: a requirement gap, an evidence gap, or an effect below the bar.",
            ),
            (
                "Deferred: ",
                "effect below 70, or R1 or R3 Unmet: there is no data to build on or no way to evaluate.",
            ),
        ]
    )
    doc.p(
        "The thresholds (70, 80, 85) are round numbers chosen to split the list into usable groups. Moving them by five points changes borderline members (Section 5 names them) but not the top three."
    )

    # ---------------- 3 unbiased
    doc.h1("3. Unbiased analysis: ranking by effect if solved")
    doc.p(
        "Evidence only. Our constraints, preferences and the ideas' difficulty play no part in this table."
    )
    rows = []
    for pid in sorted(PIDS, key=lambda p: -EFF[p]):
        m, b, a, e, s, _ = EFFECT[pid]
        rows.append([RANKS[0.0][pid], pid, PAIN_NAMES[pid], m, b, a, e, s, EFF[pid]])
    doc.table(
        ["#", "ID", "Pain point", "Mag.", "Bre.", "Addr.", "Evid.", "Speed", "Effect /100"],
        rows,
        [0.8, 1.4, 6.6, 1.1, 1.1, 1.2, 1.2, 1.3, 2.3],
        font_pt=8.5,
    )
    doc.h2("3.1 Reading the unbiased table")
    doc.bullets(
        [
            (
                "Card fraud (B2C-8) and late payments (B2B-7) lead, ",
                "and for the same reason: the problem is large, well documented, and the prediction is the decision. Nobody has to change their behaviour for the model to work; it just blocks the transaction or orders the call list.",
            ),
            (
                "Cart abandonment (B2C-1) is third, ",
                "held off the top only because Baymard's own evidence says most of the recoverable USD 260 billion comes from checkout design, not prediction. ML addresses a slice.",
            ),
            (
                "The largest single number, downtime at USD 1.4 trillion (B2B-9), ranks twelfth. ",
                "Its evidence status is Secondary: the Siemens page could not be read. Under this method a number we could not verify at source cannot carry a top rank, however large. That is the method working as intended, and Section 7 names what would change it.",
            ),
            (
                "Purchase regret and rep-free buying (B2B-2, B2B-4) sit last ",
                "not because they are unimportant but because a prediction cannot fix an expectation mismatch. They are process problems with an ML-shaped early warning attached.",
            ),
        ]
    )

    # ---------------- 4 biased
    doc.h1("4. Biased analysis: ranking after constraints and preferences")
    doc.p(
        "The same nineteen pain points with the feasibility score blended in at w = 0.5. The 'Route' column names the Brainstorm 01 idea each pain point was scored through."
    )
    rows = []
    for pid in sorted(PIDS, key=lambda p: (-BLENDS[0.5][p], -EFF[p])):
        route, dta, cpu, eff_, ev, dif, _ = FEAS[pid]
        rows.append(
            [
                RANKS[0.5][pid],
                pid,
                PAIN_NAMES[pid],
                route,
                dta,
                cpu,
                eff_,
                ev,
                dif,
                FEA[pid],
                BLENDS[0.5][pid],
            ]
        )
    doc.table(
        [
            "#",
            "ID",
            "Pain point",
            "Route",
            "Data",
            "CPU",
            "Eff.",
            "Eval.",
            "Diff.",
            "Feas.",
            "Blend",
        ],
        rows,
        [0.8, 1.3, 5.4, 1.2, 1.0, 1.0, 1.0, 1.0, 1.0, 1.2, 1.3],
        font_pt=8.0,
    )

    # ---------------- 5 transition
    doc.h1("5. The transition: what moves, and why")
    doc.p(
        "Rank at each setting of the dial. A pain point whose rank is the same in every column is robust to the weighting; one that moves several places is being carried, up or down, by our situation rather than by the evidence."
    )
    rows = []
    for pid in sorted(PIDS, key=lambda p: RANKS[0.0][p]):
        r0, r25, r50, r75 = (RANKS[w][pid] for w in BLEND_W)
        delta = r0 - r50
        arrow = "same" if delta == 0 else (f"up {delta}" if delta > 0 else f"down {-delta}")
        rows.append([pid, PAIN_NAMES[pid], r0, r25, r50, r75, arrow])
    doc.table(
        [
            "ID",
            "Pain point",
            "w=0 (unbiased)",
            "w=0.25",
            "w=0.5 (biased)",
            "w=0.75",
            "Move 0 to 0.5",
        ],
        rows,
        [1.4, 6.4, 2.0, 1.6, 2.0, 1.6, 2.0],
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.h2("5.1 Stable positions")
    doc.p(
        "Late payments (B2B-7), card fraud (B2C-8) and cart abandonment (B2C-1) never leave the top three at any setting of the dial; only at w = 0.75, where feasibility outweighs effect three to one, does consumer churn (B2C-7) join them at the top. Whatever weight is put on our situation, these are the pain points the evidence says matter most and that we can also build. The recommendation in Section 9 rests on this stability, not on any single score."
    )
    doc.h2("5.2 Carried up by feasibility")
    doc.bullets(
        [
            (
                "Patient no-shows (B2C-9) ",
                f"rise from {RANKS[0.0]['B2C-9']}th to {RANKS[0.5]['B2C-9']}th. Nothing about the problem got bigger; it has a perfect public dataset and trains in seconds. Brainstorm 01's equal weights put it on the shortlist for exactly this reason. Under effect-first rules it is Secondary.",
            ),
            (
                "Consumer churn (B2C-7) ",
                f"rises from {RANKS[0.0]['B2C-7']}th to {RANKS[0.5]['B2C-7']}th on the strength of the KKBox dataset.",
            ),
            (
                "Predictive maintenance (B2B-9) ",
                f"rises from {RANKS[0.0]['B2B-9']}th to {RANKS[0.5]['B2B-9']}th: the data is excellent even though the headline evidence is not verified.",
            ),
        ]
    )
    doc.h2("5.3 Carried down by feasibility")
    doc.bullets(
        [
            (
                "Repeating information (B2C-5) ",
                f"falls from {RANKS[0.0]['B2C-5']}th to {RANKS[0.5]['B2C-5']}th. Its most natural solution, handoff summarisation, is slow to iterate on CPU and hard to evaluate. It stays Primary only because a second route, identity resolution, meets every requirement.",
            ),
            (
                "Speed and transparency expectations (B2C-4) ",
                f"fall from {RANKS[0.0]['B2C-4']}th to {RANKS[0.5]['B2C-4']}th because explanation quality is subjective. This is the component pain point; it is meant to ride along with whichever project is chosen.",
            ),
            (
                "Returns (B2C-2) ",
                f"drift from {RANKS[0.0]['B2C-2']}th to {RANKS[0.5]['B2C-2']}th. The problem is huge; the public data records cancellations rather than post-delivery returns, and that label gap is what pushes it into Secondary.",
            ),
        ]
    )
    doc.callout(
        "The preference bias (differentiation) is the only reason card fraud was left off the Brainstorm 01 shortlist. With effect first, it is P1. Whether to act on that depends on the owner's answer to 'what is this project for' (Brainstorm 01, Section 10.3): a portfolio piece is hurt by a crowded topic; a learning project or a product is not.",
        label="Worth noticing",
    )

    # ---------------- 6 segregation
    doc.h1("6. Segregated results: Primary, Secondary, Deferred")
    tier_order = ["Primary P1", "Primary P2", "Secondary", "Deferred"]
    for t_name in tier_order:
        members = [p for p in PIDS if TIERS[p][0] == t_name]
        members.sort(key=lambda p: -EFF[p])
        doc.h2(
            f"6.{tier_order.index(t_name) + 1} {t_name}  ({len(members)} pain point{'s' if len(members) != 1 else ''})"
        )
        if t_name == "Primary P1":
            doc.p(
                "Effect at or above 85 and every requirement Met or, at most, one Partial. Ready to specify now."
            )
        elif t_name == "Primary P2":
            doc.p(
                "Effect 80 to 84.9 with requirements met. Ready now; a notch less impact than P1."
            )
        elif t_name == "Secondary":
            doc.p(
                "High enough effect to matter, but held back by one binding constraint. The 'Unlock' column states what would move each into Primary. This tier was assigned after the initial effect analysis, by checking the solution requirements."
            )
        else:
            doc.p(
                "No public data and no way to evaluate. Real problems; not buildable here without a partner."
            )
        rows = []
        for p in members:
            unmet, partial = req_counts(p)
            rows.append(
                [
                    p,
                    PAIN_NAMES[p],
                    EFF[p],
                    BLENDS[0.5][p],
                    REQS[p]["route"],
                    f"{unmet} unmet / {partial} partial",
                    TIERS[p][1] if t_name != "Secondary" else TIERS[p][1],
                    REQS[p]["unlock"],
                ]
            )
        doc.table(
            ["ID", "Pain point", "Effect", "Blend", "Route", "Reqs", "Binding reason", "Unlock"],
            rows,
            [1.2, 3.6, 1.2, 1.2, 1.2, 1.9, 3.3, 3.4],
            font_pt=8.0,
            bold_first_col=True,
        )

    # ---------------- 7 cards
    doc.h1("7. Detailed pain-point score cards")
    doc.p(
        "One card per pain point: effect sub-scores with rationale, feasibility sub-scores with rationale, rank movement, the requirement checklist for the best route, secondary routes, tier and unlock condition. Ordered by unbiased rank."
    )
    for pid in sorted(PIDS, key=lambda p: (RANKS[0.0][p], p)):
        m, b, a, e, s, e_rat = EFFECT[pid]
        route, dta, cpu, eff_, ev, dif, f_rat = FEAS[pid]
        req = REQS[pid]
        t_name, t_reason = TIERS[pid]
        doc.h3(f"{pid}  {PAIN_NAMES[pid]}")
        req_lines = []
        for rid, (st, note) in req["reqs"].items():
            line = f"{rid} {REQ_NAMES[rid]}: {status_word(st)}"
            if note:
                line += f" ({note})"
            req_lines.append(line)
        sec_lines = (
            "; ".join(f"{i} {IDEA_NAMES[i]}: {gap}" for i, gap in req["secondary"])
            or "None identified."
        )
        doc.kv_table(
            [
                ("Tier", f"{t_name}. {t_reason}."),
                (
                    "Effect if solved",
                    f"{EFF[pid]} / 100  (Magnitude {m}, Breadth {b}, Addressable {a}, Evidence {e}, Speed {s}). {e_rat}",
                ),
                (
                    "Feasibility (via route)",
                    f"{FEA[pid]} / 100 via {route} {IDEA_NAMES[route]}  (Data {dta}, CPU {cpu}, Effort {eff_}, Evaluable {ev}, Differentiation {dif}). {f_rat}",
                ),
                (
                    "Rank movement",
                    f"Unbiased #{RANKS[0.0][pid]}  to  biased #{RANKS[0.5][pid]}  (blend {BLENDS[0.5][pid]}).",
                ),
                ("Requirements (best route)", "  |  ".join(req_lines)),
                ("Secondary routes", sec_lines),
                ("Unlock", req["unlock"]),
            ],
            widths_cm=(3.4, 13.6),
            font_pt=9,
        )

    # ---------------- 8 vs brainstorm
    doc.h1("8. What this changes versus the Brainstorm 01 shortlist")
    doc.p(
        "Brainstorm 01 shortlisted six ideas by an equal-weight score. Read through this analysis, pain point by pain point:"
    )
    idea_to_pid = {}
    for pid in PIDS:
        idea_to_pid.setdefault(REQS[pid]["route"], pid)
    # explicit mapping for the shortlist ideas whose route differs
    explicit = {
        "I-09": "B2C-2",
        "I-11": "B2B-7",
        "I-03": "B2B-1",
        "I-01": "B2C-1",
        "I-12": "B2C-7",
        "I-18": "B2C-9",
    }
    rows = []
    verdicts = {
        "I-11": "Confirmed. Top two on both rankings; the single least crowded high-effect problem on the list.",
        "I-01": "Confirmed. Top three on both rankings. Scope note: the model is a slice on top of checkout design.",
        "I-12": "Confirmed at P2. Effect is solid, feasibility is the best on the list; the involuntary split remains the angle.",
        "I-09": "Downgraded to Secondary. The USD 849.9B effect is real; the public label (cancellations, not returns) is the binding gap. Unlock: post-delivery return data.",
        "I-03": "Downgraded to Secondary. Stall is where pipeline dies, but public CRM data lacks the engagement signals. Unlock: a real CRM export.",
        "I-18": "Downgraded to Secondary. It was shortlisted because it is easy, not because it is large. Effect 71 is below the bar.",
    }
    for i in BRAINSTORM_SHORTLIST:
        pid = explicit[i]
        rows.append([i, IDEA_NAMES[i], pid, TIERS[pid][0], verdicts[i]])
    doc.table(
        ["Idea", "Name", "Pain point", "Tier now", "Verdict"],
        rows,
        [1.2, 4.4, 1.6, 2.2, 7.6],
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.p("And one addition the shortlist missed:")
    doc.table(
        ["Idea", "Name", "Pain point", "Tier now", "Verdict"],
        [
            [
                "I-14",
                IDEA_NAMES["I-14"],
                "B2C-8",
                TIERS["B2C-8"][0],
                "Promoted to P1. The highest unbiased effect on the list; it was excluded from the shortlist only by the differentiation preference. Crowded, but the problem is USD 33.41 billion and the evaluation is exact.",
            ]
        ],
        [1.2, 4.4, 1.6, 2.2, 7.6],
        font_pt=8.5,
        bold_first_col=True,
    )

    # ---------------- 9 recommendation
    doc.h1("9. Recommendation and the owner's decision")
    doc.p(
        "Three pain points are robust: they lead at every setting of the dial and their best routes meet the requirements. They are presented as the recommended set, in the order the evidence puts them, with the one honest caveat each carries."
    )
    doc.table(
        ["Priority", "Pain point", "Route", "Why", "Caveat"],
        [
            [
                "1",
                "B2B-7 Late payment is structural",
                "I-11 Invoice overdue predictor and collections prioritiser",
                "Effect 92: half of B2B credit sales overdue, verified at source; prediction directly orders the collections work; least crowded high-effect problem found.",
                "Public data is small (2,466 invoices). The project must show it generalises, most likely through a synthetic ledger built from Atradius's published distributions.",
            ],
            [
                "2",
                "B2C-8 Payment card fraud",
                "I-14 Card-fraud detection with cost-sensitive thresholds",
                "Effect 94, the highest on the list; prediction is the decision; three strong datasets; exact evaluation.",
                "The most crowded topic in applied ML. Only worth choosing if the project's purpose is learning or product, not portfolio distinctiveness.",
            ],
            [
                "3",
                "B2C-1 Cart abandonment",
                "I-01 Purchase-intent and abandonment predictor",
                "Effect 88; USD 260 billion recoverable; real-time; fastest path to a working demo.",
                "The recoverable value is mostly checkout design. The model's own contribution (intervention targeting) can only be proven in a live test.",
            ],
        ],
        [1.4, 3.2, 3.6, 5.0, 3.8],
        font_pt=8.0,
        bold_first_col=True,
    )
    doc.p(
        "If the owner wants one answer: B2B-7. It is the only pain point that is top-two on both the unbiased and biased rankings and also scores 5 on differentiation. It is also the least glamorous problem on the list, which is usually a sign that it is under-served."
    )
    doc.p(
        "Whichever is chosen, B2C-4 (the explanation layer, I-22) should ship with it. The evidence that 95% of customers expect explanations and 37% of companies provide them applies to every one of the three."
    )
    doc.callout(
        "The owner's six open questions from Brainstorm 01, Section 10.3, are still open. The answer to 'what is this project for' decides between priority 1 and 2 above; the answer to 'do you have access to any real data' could promote B2C-2 (returns) or B2B-1 (deal stall) straight from Secondary to the top.",
        label="Decision",
    )

    # ---------------- appendix A
    doc.h1("Appendix A: Bias register")
    doc.p("Every deliberate weighting in this analysis, so it can be challenged.")
    doc.table(
        ["#", "Bias", "Where it acts", "Direction", "How to remove it"],
        [
            [
                "1",
                "CPU-only machine",
                "Feasibility: CPU fit (15)",
                "Penalises deep-learning routes (summarisation, large transformers).",
                "A cloud GPU; re-score CPU fit to 5 for all.",
            ],
            [
                "2",
                "No proprietary data",
                "Feasibility: Public data (25); Requirement R1",
                "Penalises B2B-specific problems (regret, stall, B2B churn) whose data is never public.",
                "A data partner; re-score R1 and Data.",
            ],
            [
                "3",
                "Solo builder, weeks not months",
                "Feasibility: Effort (20)",
                "Favours tabular problems with clean labels.",
                "A team or a longer horizon.",
            ],
            [
                "4",
                "Must be provable offline",
                "Feasibility: Evaluable (25); Requirements R3, R5",
                "Penalises interventions whose value shows only in live tests (uplift, personalisation guardrails).",
                "Access to a live environment.",
            ],
            [
                "5",
                "Preference for uncrowded topics",
                "Feasibility: Differentiation (15)",
                "Penalises fraud and churn; favours late payments and identity resolution. A taste, not evidence.",
                "Set the weight to 0 if the purpose is learning or product rather than portfolio.",
            ],
            [
                "6",
                "Addressable-by-ML judgement",
                "Effect: Addressable (30)",
                "The one judgement inside the 'unbiased' score. It is the author's estimate of how much of each problem a prediction can move; no source provides it.",
                "Argue the individual scores in Section 7; each has a stated rationale.",
            ],
            [
                "7",
                "Evidence weighting",
                "Effect: Evidence (15)",
                "Rewards verified, recent, independent sources; punishes vendor surveys and unreadable pages. Vendor CX surveys (Salesforce, Zendesk) sell software and may frame numbers accordingly.",
                "Verify the Secondary sources at origin; re-score.",
            ],
            [
                "8",
                "Blend at 0.5 and thresholds at 70/80/85",
                "Sections 4 to 6",
                "Round numbers chosen for usable group sizes.",
                "Section 5 shows w = 0.25 and 0.75; moving thresholds by five changes only borderline members (B2B-6 at 78, B2C-9 at 71, B2C-7 at 81).",
            ],
        ],
        [0.7, 3.2, 3.6, 5.3, 4.2],
        font_pt=8.0,
    )

    # ---------------- appendix B
    doc.h1("Appendix B: Full score matrices")
    doc.h2("B.1 Effect sub-scores and weights")
    doc.p(
        "Weights: "
        + ", ".join(f"{k} {v}" for k, v in EFFECT_WEIGHTS.items())
        + ". Score = sum of weight x (sub-score / 5)."
    )
    rows = [[p, PAIN_NAMES[p], *EFFECT[p][:5], EFF[p]] for p in PIDS]
    doc.table(
        ["ID", "Pain point", "Mag.", "Bre.", "Addr.", "Evid.", "Speed", "Effect"],
        rows,
        [1.4, 7.4, 1.2, 1.2, 1.3, 1.3, 1.4, 1.8],
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.h2("B.2 Feasibility sub-scores and weights")
    doc.p(
        "Weights: "
        + ", ".join(f"{k} {v}" for k, v in FEAS_WEIGHTS.items())
        + ". Scored via each pain point's best route."
    )
    rows = [[p, PAIN_NAMES[p], FEAS[p][0], *FEAS[p][1:6], FEA[p]] for p in PIDS]
    doc.table(
        ["ID", "Pain point", "Route", "Data", "CPU", "Eff.", "Eval.", "Diff.", "Feas."],
        rows,
        [1.4, 6.4, 1.3, 1.1, 1.1, 1.1, 1.2, 1.2, 1.4],
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.h2("B.3 Blended scores at each dial setting")
    rows = [[p, PAIN_NAMES[p], *(BLENDS[w][p] for w in BLEND_W)] for p in PIDS]
    doc.table(
        ["ID", "Pain point", "w=0", "w=0.25", "w=0.5", "w=0.75"],
        rows,
        [1.4, 8.4, 1.8, 1.8, 1.8, 1.8],
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.h2("B.4 Requirement matrix")
    rows = []
    for p in PIDS:
        r = REQS[p]["reqs"]
        rows.append(
            [
                p,
                REQS[p]["route"],
                *(status_word(r[k][0]) for k in ("R1", "R2", "R3", "R4", "R5", "R6")),
                TIERS[p][0],
            ]
        )
    doc.table(
        ["ID", "Route", "R1", "R2", "R3", "R4", "R5", "R6", "Tier"],
        rows,
        [1.4, 1.4, 1.7, 1.7, 1.7, 1.7, 1.7, 1.7, 2.4],
        font_pt=8.5,
        bold_first_col=True,
    )

    doc.save(OUT)
    print(f"saved: {OUT}")
    # console summary for the log
    for t_name in ("Primary P1", "Primary P2", "Secondary", "Deferred"):
        members = sorted((p for p in PIDS if TIERS[p][0] == t_name), key=lambda p: -EFF[p])
        print(f"{t_name:11s}: " + ", ".join(f"{p}({EFF[p]:.0f})" for p in members))


if __name__ == "__main__":
    build()
