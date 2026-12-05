"""High-consequence review annotations for the fictional Aurelia training scenario.

No scoring or audit schedule changes are performed by this module.
"""
from __future__ import annotations

import json

DECISIONS = (
    "Additional assessment required",
    "Recommend priority audit (subject to approval)",
    "Monitor and document audit deferral",
)


def needs_review(audit):
    impact, likelihood = int(audit["impact"]), int(audit["likelihood"])
    return (impact == 5 and likelihood in (1, 2)) or (impact == 4 and likelihood == 1)


def review_candidates(planned):
    return [r for r in planned if needs_review(r)]


def normalize_reviews(value):
    if not isinstance(value, dict):
        raise ValueError("High-impact reviews must be a JSON object.")
    result = {}
    for raw_key, entry in value.items():
        try:
            audit_id = int(raw_key)
        except (ValueError, TypeError):
            raise ValueError("Invalid review audit ID.") from None
        if not (1 <= audit_id <= 100000) or not isinstance(entry, dict):
            raise ValueError("Invalid high-impact review entry.")
        decision = entry.get("decision", "")
        rationale = entry.get("rationale", "")
        reviewer = entry.get("reviewer", "")
        if (decision not in DECISIONS or not isinstance(rationale, str)
                or not 5 <= len(rationale.strip()) <= 2000
                or not isinstance(reviewer, str) or len(reviewer) > 100):
            raise ValueError(f"Review #{audit_id} has invalid decision or rationale.")
        try:
            impact, likelihood = int(entry["impact"]), int(entry["likelihood"])
        except (KeyError, ValueError, TypeError):
            raise ValueError(f"Review #{audit_id} is missing its risk snapshot.") from None
        if not (1 <= impact <= 5 and 1 <= likelihood <= 5):
            raise ValueError("Invalid risk snapshot in review.")
        result[str(audit_id)] = dict(decision=decision, rationale=rationale.strip(),
                                     reviewer=reviewer.strip(), impact=impact,
                                     likelihood=likelihood)
    return result


def save_review(audit, decision, rationale, reviewer=""):
    return normalize_reviews({str(audit["id"]): {
        "decision": decision, "rationale": rationale, "reviewer": reviewer,
        "impact": int(audit["impact"]), "likelihood": int(audit["likelihood"]),
    }})[str(audit["id"])]


def review_status(audit, reviews):
    entry = reviews.get(str(audit["id"]))
    if not entry:
        return "Review required"
    if int(entry.get("impact", -1)) != int(audit["impact"]) or int(entry.get("likelihood", -1)) != int(audit["likelihood"]):
        return "Re-review required"
    return "Decision documented"


def export_complete_scenario(scenario_json, reviews):
    """Add review notes to the existing v2 scenario without changing its schema version."""
    data = json.loads(scenario_json)
    data["high_impact_reviews"] = normalize_reviews(reviews)
    return json.dumps(data, ensure_ascii=False, indent=2)


def import_reviews(raw):
    """Old v1/v2 JSON without reviews remains valid."""
    if len(raw) > 750_000:
        raise ValueError("Scenario exceeds 750 KB.")
    parsed = json.loads(raw.decode("utf-8"))
    return normalize_reviews(parsed.get("high_impact_reviews", {}))
