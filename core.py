"""Pure planning logic for Project Aurelia. No network calls, no Streamlit dependency."""
from __future__ import annotations

import csv
import io
import json
from copy import deepcopy

YEARS = (2027, 2028, 2029)
FUNCTIONS = ("Govern", "Identify", "Protect", "Detect", "Respond", "Recover")
DEFAULT_CAPACITY = {2027: 6, 2028: 5, 2029: 4}
AUDITS = [
    (1, "Payment systems and SWIFT security", "Protect", 5, 5, "Payments, SWIFT CSP, critical transaction paths"),
    (2, "Privileged access management and IAM", "Protect", 5, 4, "PAM, access approvals, MFA, privileged account reviews"),
    (3, "Vulnerability, patch and OS lifecycle management", "Identify", 5, 4, "Scans, remediation, EOL/EOS, patch exception management"),
    (4, "Network security, segmentation and insecure protocols", "Protect", 5, 4, "Zones, firewall rules, Telnet/FTP, management access"),
    (5, "Cyber incident response and escalation", "Respond", 5, 4, "IR plans, reporting, tabletop exercises, escalation"),
    (6, "SIEM, security logging and monitoring", "Detect", 4, 4, "Source coverage, log retention, detection and monitoring"),
    (7, "Cryptographic controls, PKI and key management", "Protect", 4, 4, "Key lifecycle, certificates, TLS, HSM controls"),
    (8, "Backup, disaster recovery and cyber resilience", "Recover", 4, 4, "Restoration tests, backup integrity, cyber recovery"),
    (9, "Third-party ICT and supply-chain security", "Govern", 5, 3, "Vendor due diligence, critical suppliers, contractual security"),
    (10, "Data protection, classification and DLP", "Protect", 5, 3, "Sensitive data classification, DLP, exfiltration controls"),
    (11, "ISMS governance, CISO oversight and risk management", "Govern", 4, 3, "Risk treatment, roles, reporting, control assurance"),
    (12, "Cloud services and external infrastructure security", "Protect", 4, 3, "Cloud inventory, shared responsibility, configurations"),
    (13, "IT asset inventory and configuration management", "Identify", 4, 3, "Asset ownership, baselines, discovery and reconciliation"),
    (14, "Endpoint protection and malware defenses", "Protect", 5, 2, "Endpoint security controls, EDR, anti-malware coverage"),
    (15, "Security awareness and phishing resilience", "Protect", 3, 3, "Training, simulations, security culture"),
    (16, "Post-Quantum Cryptography Readiness & Migration Audit", "Govern", 5, 2, "Cryptographic inventory, quantum-vulnerable algorithms, PKI, key management, crypto-agility, vendor readiness, long-term data confidentiality, and PQC migration strategy"),
]

def defaults():
    return [dict(id=i, audit_unit=name, function=func, impact=impact, likelihood=likelihood,
                 scope=scope, fixed_year="Auto") for i, name, func, impact, likelihood, scope in AUDITS]

def risk_band(score):
    if score >= 20:
        return "Critical"
    if score >= 15:
        return "High"
    if score >= 8:
        return "Moderate"
    return "Low"

def risk_score(audit):
    return int(audit["impact"]) * int(audit["likelihood"])

MAX_AUDIT_UNITS = 100


def next_audit_id(audits):
    """Never reuse an ID used by another currently registered audit."""
    return max((int(a["id"]) for a in audits), default=0) + 1


def normalize_audits(value):
    if not isinstance(value, list) or not (len(AUDITS) <= len(value) <= MAX_AUDIT_UNITS):
        raise ValueError(f"Scenario must contain between {len(AUDITS)} and {MAX_AUDIT_UNITS} audit units.")
    expected = {a[0] for a in AUDITS}
    seen_ids = set()
    result = []
    for row in value:
        if not isinstance(row, dict):
            raise ValueError("Each audit unit must be an object.")
        try:
            audit_id = int(row["id"])
            impact = int(row["impact"])
            likelihood = int(row["likelihood"])
            func = str(row["function"])
            fixed = str(row.get("fixed_year", "Auto"))
            name = str(row["audit_unit"]).strip()
            scope = str(row.get("scope", ""))[:2000]
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Invalid audit fields.") from exc
        if not (1 <= audit_id <= 100000 and 1 <= impact <= 5 and 1 <= likelihood <= 5):
            raise ValueError("Invalid ID or risk values (must be 1–5).")
        if func not in FUNCTIONS or fixed not in {"Auto", "2027", "2028", "2029"}:
            raise ValueError("Invalid CSF function or fixed year.")
        if not name or len(name) > 160:
            raise ValueError("Audit unit name must be 1–160 characters.")
        if audit_id in seen_ids:
            raise ValueError("Audit IDs must be unique.")
        seen_ids.add(audit_id)
        result.append(dict(id=audit_id, audit_unit=name, function=func,
                           impact=impact, likelihood=likelihood, scope=scope,
                           fixed_year=fixed))
    if not expected.issubset(seen_ids):
        raise ValueError("All original 15 audit units must remain in the scenario.")
    return sorted(result, key=lambda a: a["id"])

def normalize_capacity(value):
    if not isinstance(value, dict):
        raise ValueError("Capacity must be an object.")
    capacity = {}
    for year in YEARS:
        n = int(value.get(str(year), value.get(year, DEFAULT_CAPACITY[year])))
        if not 0 <= n <= 30:
            raise ValueError("Annual capacity must be between 0 and 30.")
        capacity[year] = n
    return capacity

def plan(audits, capacity):
    """Honour hard-fixed years, then schedule remaining units by risk, high to low.
    Fixed-year overflow remains unscheduled and raises a visible planning warning.
    """
    audits = normalize_audits(audits)
    capacity = normalize_capacity(capacity)
    slots = deepcopy(capacity)
    assigned = {}
    warnings = []
    for row in audits:
        if row["fixed_year"] != "Auto":
            year = int(row["fixed_year"])
            if slots[year] > 0:
                assigned[row["id"]] = year
                slots[year] -= 1
            else:
                assigned[row["id"]] = None
                warnings.append(f"Audit #{row['id']} requires {year}, but that year's capacity is full.")
    waiting = sorted((a for a in audits if a["fixed_year"] == "Auto"),
                     key=lambda a: (-risk_score(a), -a["impact"], a["id"]))
    for row in waiting:
        year = next((y for y in YEARS if slots[y] > 0), None)
        assigned[row["id"]] = year
        if year is not None:
            slots[year] -= 1
    result = []
    for row in audits:
        updated = dict(row)
        score = risk_score(row)
        updated.update(score=score, band=risk_band(score), year=assigned.get(row["id"]))
        result.append(updated)
    unplanned = [r for r in result if r["year"] is None]
    if unplanned:
        warnings.append(f"{len(unplanned)} of {len(audits)} audit units remain unplanned: adjust annual capacity or fixed years.")
    return result, warnings

def scenario_json(audits, capacity):
    return json.dumps({"schema_version": 1, "project": "Aurelia", "audits": normalize_audits(audits),
                       "capacity": {str(k): v for k, v in normalize_capacity(capacity).items()}},
                      indent=2, ensure_ascii=False)

def import_scenario(raw_bytes):
    if len(raw_bytes) > 500_000:
        raise ValueError("Scenario file is too large.")
    obj = json.loads(raw_bytes.decode("utf-8"))
    if obj.get("schema_version") != 1:
        raise ValueError("Unsupported scenario version.")
    return normalize_audits(obj["audits"]), normalize_capacity(obj["capacity"])

def csv_bytes(planned):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Audit unit", "NIST CSF function", "Impact", "Likelihood", "Risk score",
                     "Risk band", "Scheduled year", "Fixed year", "Scope / topical requirements"])
    for r in sorted(planned, key=lambda r: (r["year"] is None, r["year"] or 9999, -r["score"])):
        writer.writerow([r["id"], r["audit_unit"], r["function"], r["impact"], r["likelihood"],
                         r["score"], r["band"], r["year"] or "Unplanned", r["fixed_year"], r["scope"]])
    return ('\ufeff' + output.getvalue()).encode('utf-8')
