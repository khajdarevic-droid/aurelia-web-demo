"""PQC Readiness & Standards Verification for Aurelia's public fictional-data demo.

No network probing of institution infrastructure, no AI calls, no risk score changes.
Only fixed official NIST URLs are requested. Vendor checks are manual evidence records.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import re

import requests
import streamlit as st

# Static catalogue backed by official NIST publication pages. The catalogue
# describes publications, not a live claim that a deployment is compliant.
PQC_REFERENCES = {
    "ML-KEM / FIPS 203": {
        "purpose": "Key encapsulation / key establishment (not a standalone encryption scheme)",
        "status": "Final (published 2024-08-13)",
        "url": "https://csrc.nist.gov/pubs/fips/203/final",
        "audit": "Where are RSA/ECC key-establishment mechanisms used, and what is the migration approach?",
    },
    "ML-DSA / FIPS 204": {
        "purpose": "Post-quantum digital signatures",
        "status": "Final (published 2024-08-13)",
        "url": "https://csrc.nist.gov/pubs/fips/204/final",
        "audit": "Which applications, certificate chains and approval workflows require digital signatures?",
    },
    "SLH-DSA / FIPS 205": {
        "purpose": "Stateless hash-based digital signatures",
        "status": "Final (published 2024-08-13)",
        "url": "https://csrc.nist.gov/pubs/fips/205/final",
        "audit": "Have signature algorithm choices and integration dependencies been evaluated?",
    },
    "PQC transition / NIST IR 8547": {
        "purpose": "Transition guidance for quantum-vulnerable public-key cryptography",
        "status": "Final (published 2026-10-27)",
        "url": "https://csrc.nist.gov/pubs/ir/8547/final",
        "audit": "Is the migration timeline risk-based and supported by an inventory and roadmap?",
    },
    "Cryptographic discovery / NIST NCCoE": {
        "purpose": "Cryptographic inventory, discovery and migration interoperability",
        "status": "Official ongoing project (publication status varies by document)",
        "url": "https://www.nccoe.nist.gov/applied-cryptography/migration-to-pqc",
        "audit": "Can management identify where quantum-vulnerable public-key cryptography is used?",
    },
    "Crypto agility / NIST CSWP 39": {
        "purpose": "Strategies and practices for crypto-agility",
        "status": "Official NIST reference; check current revision",
        "url": "https://csrc.nist.gov/Projects/Post-Quantum-Cryptography/publications",
        "audit": "Can algorithms be replaced with limited changes to systems and processes?",
    },
}

PQC_EVIDENCE = [
    ("Cryptographic inventory", "Inventory of algorithms, keys, certificates, protocols, applications and owners"),
    ("RSA/ECC dependencies", "Locations and uses of quantum-vulnerable public-key cryptography"),
    ("Long-term confidentiality", "Data classification and confidentiality retention periods"),
    ("Governance", "Approved strategy, responsible owners and risk acceptance records"),
    ("Migration roadmap", "Prioritized milestones, dependencies, funding and testing plans"),
    ("PKI and HSM", "Certificate authority, digital signature and hardware security module dependencies"),
    ("Vendor readiness", "Dated product/version-specific official vendor evidence and support conditions"),
    ("Crypto agility", "Change mechanisms, interoperability assessments and rollback arrangements"),
    ("Security testing", "Non-production interoperability and migration test results"),
    ("Monitoring", "Progress reports, exceptions, remediation and management oversight"),
]

VENDOR_SOURCES = {
    "Microsoft": "https://learn.microsoft.com/en-us/security/",
    "IBM": "https://www.ibm.com/quantum/quantum-safe",
    "Oracle": "https://docs.oracle.com/",
    "Cisco": "https://www.cisco.com/",
    "Juniper": "https://www.juniper.net/",
    "Broadcom / VMware": "https://support.broadcom.com/",
    "Red Hat": "https://access.redhat.com/",
    "Other / not listed": "",
}


def official_url_status(url: str) -> dict:
    """Check a fixed NIST HTTPS publication URL; do NOT scrape or infer content.

    URLs must exactly match the curated set, preventing arbitrary URL fetches/SSRF.
    A positive HTTP response is proof of reachability only, NOT verification
    of the page's claims, current revision or any product's compliance.
    """
    if url not in {ref["url"] for ref in PQC_REFERENCES.values()}:
        raise ValueError("Only pre-approved NIST reference URLs can be checked")
    try:
        response = requests.get(
            url, timeout=(4, 12), allow_redirects=False,
            headers={"User-Agent": "Aurelia-Public-Demo/2.7 (official-reference-check)"},
        )
        reachable = 200 <= response.status_code < 300
        return {"reachable": reachable, "http_status": response.status_code,
                "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    except requests.RequestException:
        return {"reachable": False, "http_status": "Unavailable / network error",
                "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def pqc_ai_context(checks, audit_id: int) -> str:
    """Conservative copy/paste context: never infer compliance from saved entries."""
    related = [x for x in checks if isinstance(x, dict)
               and x.get("category", "").startswith("PQC ")
               and str(x.get("audit_id", "")) in ("0", str(audit_id))]
    lines = ["PQC AUDIT CONTEXT — PUBLIC REFERENCES / UNVALIDATED AUDITOR INPUTS",
             "Never treat a saved source link or checklist entry as proof of compliance.",
             "Validate all applicability, versions, citations, and internal audit evidence."]
    for entry in related[-8:]:
        label = re.sub(r"[\r\n]+", " ", str(entry.get("query", "")))[:100]
        outcome = re.sub(r"[\r\n]+", " ", str(entry.get("result", "")))[:180]
        lines.append(f"- {label}: {outcome}")
    if not related:
        lines.append("No PQC verification items saved for this audit yet.")
    lines.append("Suggested procedures: examine inventory, vulnerable algorithms, long-term data, "
                 "PKI/HSM, vendor documentation, roadmap and testing evidence.")
    return "\n".join(lines)


def render_pqc_center(linked: int, save_check, checks) -> None:
    """Embedded section; save_check is the existing Fact Center callback."""
    st.markdown("#### 🔐 PQC Readiness & Standards Verification")
    st.caption("Public-source references + auditor evidence planning. No infrastructure scans, "
               "AI requests, impact/likelihood changes or automatic compliance assertions.")
    st.warning("PUBLIC DEMO ONLY: Use fictional or public product names. Do not enter "
               "internal crypto inventories, certificates, system identifiers or confidential findings.")

    subtabs = st.tabs(["NIST references", "Migration guidance", "Evidence checklist", "Vendor tracker", "AI-ready context"])

    with subtabs[0]:
        ref_name = st.selectbox("Official PQC reference", list(PQC_REFERENCES), key="pqc_reference")
        ref = PQC_REFERENCES[ref_name]
        st.markdown(f"**Publication/project:** {ref_name}")
        st.write("**Published status (curated):** " + ref["status"])
        st.write("**Purpose:** " + ref["purpose"])
        st.write("**Audit consideration:** " + ref["audit"])
        st.markdown("Official NIST source: " + ref["url"])
        st.info("The published status above is a curated reference, not an automatically "
                "parsed live publication status. Confirm revisions and applicability on the official page.")
        if st.button("Check official page availability", key="pqc_http_check"):
            st.session_state.pqc_last_reachability = (ref_name, official_url_status(ref["url"]))
        last = st.session_state.get("pqc_last_reachability")
        if last and last[0] == ref_name:
            outcome = last[1]
            if outcome["reachable"]:
                st.success(f"Official page reachable (HTTP {outcome['http_status']}) at {outcome['checked_at']} UTC. "
                           "Page contents, revision and applicability were NOT verified automatically.")
            else:
                st.warning(f"Page availability not confirmed (HTTP/result: {outcome['http_status']}). "
                           "Open the official source manually.")
        if st.button("Save PQC reference for review", key="pqc_ref_save"):
            save_check("PQC reference", ref_name,
                       "Official reference identified; revision, applicability and any compliance require manual review. "
                       + ref["status"], ref["url"], linked)
            st.success("Reference recorded in the existing Saved checks log.")

    with subtabs[1]:
        st.markdown("**PQC transition — official NIST guidance**")
        st.markdown("- **FIPS 203, 204, 205:** finalized in August 2024.")
        st.markdown("- **NIST IR 8547:** final transition guidance published October 27, 2026.")
        st.markdown("- A **2035 transition target** is discussed in the NIST context; do not treat it "
                    "as a legal deadline for every organization or for a central bank in Bosnia and Herzegovina.")
        st.markdown("Official source: https://csrc.nist.gov/pubs/ir/8547/final")
        st.markdown("Official inventory guidance: https://www.nccoe.nist.gov/applied-cryptography/migration-to-pqc")
        st.info("Audit question: Does the organization have a risk-based, approved roadmap "
                "covering long-lived sensitive data, prioritization, suppliers, PKI/HSM and crypto agility?")
        if st.button("Save transition guidance reference", key="pqc_timeline_save"):
            save_check("PQC transition", "NIST IR 8547 / transition roadmap",
                       "Reference to published NIST transition guidance only; local legal applicability, "
                       "internal migration plan and deadlines NOT verified.",
                       PQC_REFERENCES["PQC transition / NIST IR 8547"]["url"], linked)
            st.success("Transition reference saved, without a compliance assertion.")

    with subtabs[2]:
        st.markdown("**Proposed evidence requests**")
        st.caption("Mark 'considered' to assemble an audit request list. Checked does NOT mean "
                   "evidence obtained, tested or a control implemented.")
        selected = []
        for code, detail in PQC_EVIDENCE:
            if st.checkbox(f"{code} — {detail}", key="pqc_evidence_" + code.lower().replace(" ", "_")):
                selected.append((code, detail))
        st.caption(f"{len(selected)} of {len(PQC_EVIDENCE)} evidence topics marked as considered.")
        if selected:
            request_text = "PQC suggested audit evidence to consider (NOT confirmed):\n" + "\n".join(
                f"- {code}: {detail}" for code, detail in selected)
            st.download_button("Download draft evidence request (.txt)", request_text,
                               file_name="aurelia_pqc_evidence_request.txt", mime="text/plain", key="pqc_evidence_txt")
            if st.button("Save selected evidence topics", key="pqc_evidence_save"):
                # Save one bounded summary record; never infer successful audit tests.
                save_check("PQC evidence", "Proposed audit evidence checklist",
                           "Topics to consider (NOT verified or obtained): " + "; ".join(x[0] for x in selected),
                           PQC_REFERENCES["Cryptographic discovery / NIST NCCoE"]["url"], linked)
                st.success("Draft checklist summary saved. Not evidence of a control.")
        else:
            st.info("Select topics to prepare a draft request list.")

    with subtabs[3]:
        st.markdown("**Vendor / product documentation tracker**")
        st.caption("Manual documentation review only. A vendor homepage is NOT evidence "
                   "that a particular hardware/software version supports PQC.")
        with st.form("pqc_vendor_form", clear_on_submit=False):
            vendor = st.selectbox("Vendor", list(VENDOR_SOURCES), key="pqc_vendor")
            product = st.text_input("Public product family (fictional or public only)",
                                    max_chars=95, key="pqc_vendor_product", placeholder="e.g. example HSM or platform")
            version = st.text_input("Public version / release (optional)",
                                    max_chars=45, key="pqc_vendor_version")
            assessment = st.selectbox("Document review status",
                                      ["Not verified", "Official documentation found (manual review)",
                                       "Evidence insufficient / version unclear"], key="pqc_vendor_status")
            submitted = st.form_submit_button("Save vendor review item")
        source = VENDOR_SOURCES[vendor]
        if source:
            st.markdown("Vendor documentation starting point: " + source)
        if submitted:
            if not product.strip():
                st.error("Enter a public or fictional product family.")
            else:
                label = f"{vendor} / {product.strip()}" + (f" / {version.strip()}" if version.strip() else "")
                save_check("PQC vendor", label,
                           assessment + "; vendor version support and PQC implementation NOT automatically verified",
                           source or "Vendor-specific source must be located", linked)
                st.success("Vendor review recorded. This does NOT confirm PQC readiness.")

    with subtabs[4]:
        st.markdown("**Context to reuse in the existing AI Advisor / AI Audit Program**")
        st.caption("Only saved PQC references and auditor-marked review topics are included. "
                   "There is no automatic AI call or claim that these are verified internal facts.")
        context = pqc_ai_context(checks, linked)
        st.code(context, language="text")
        st.download_button("Download AI-ready context (.txt)", context,
                           file_name="aurelia_pqc_ai_context.txt", mime="text/plain", key="pqc_context_txt")
        st.info("To use: copy the context into the Audit Advisor or Audit Program notes for "
                "the PQC audit area, then generate a draft. Keep the human-review warning.")
