"""PQC Readiness & Standards Verification for Aurelia's public fictional-data demo.

No network probing of institution infrastructure, no AI calls, no risk score changes.
Only fixed curated official NIST URLs are requested. Vendor checks are manual evidence records.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import re

import requests
import streamlit as st
from ui_i18n import tr

# Static catalogue backed by official NIST publication pages. The catalogue
# describes publications, not a live claim that a deployment is compliant.
PQC_REFERENCES = {
    "ML-KEM / FIPS 203": {
        "purpose": "Key encapsulation / key establishment (not a standalone encryption scheme)",
        "status": "Final (published 2024-08-13)",
        "url": "https://csrc.nist.gov/pubs/fips/203/final",
        "audit": "Where are RSA/ECC key-establishment mechanisms used, and what is the migration approach?",
    },
    "RSA (classical; NOT quantum-resistant) / NIST SP 800-56B Rev. 2": {
        "purpose": "Traditional RSA-based public-key key establishment. RSA is NOT post-quantum resistant; identify dependencies for migration. For RSA signatures, also consult FIPS 186-5.",
        "status": "NIST SP 800-56B Rev. 2: Final (published 2019-03-21; reaffirmed 2026-01-06). This is NOT a PQC standard.",
        "url": "https://csrc.nist.gov/pubs/sp/800/56/b/r2/final",
        "audit": "Which systems, services, certificates and key-establishment workflows rely on RSA, and is there an approved migration plan?",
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
    "LMS / HSS / NIST SP 800-208": {
        "purpose": "Stateful hash-based digital signatures; HSS is a hierarchical multi-tree LMS variant. State must be protected against reuse.",
        "status": "NIST SP 800-208: Final (October 2020); approved parameter sets and use restrictions apply.",
        "url": "https://csrc.nist.gov/pubs/sp/800/208/final",
        "audit": "Are private-key state, signing counters, hardware key protection and backup/recovery procedures controlled to prevent state reuse?",
    },
    "XMSS / XMSS-MT / NIST SP 800-208": {
        "purpose": "Stateful hash-based digital signatures; XMSS-MT uses a multi-tree structure. Not intended as a general drop-in signature replacement.",
        "status": "NIST SP 800-208: Final (October 2020); only specified parameter sets and protected implementations are covered.",
        "url": "https://csrc.nist.gov/pubs/sp/800/208/final",
        "audit": "Has the auditor examined key-state persistence, anti-rollback protections, supported parameters and hardware module controls?",
    },
    "ECDSA (classical; NOT quantum-resistant) / FIPS 186-5": {
        "purpose": "Elliptic-curve digital signatures; classical public-key cryptography vulnerable to a sufficiently capable quantum computer.",
        "status": "FIPS 186-5: Final (February 2023). This is NOT a PQC standard.",
        "url": "https://csrc.nist.gov/pubs/fips/186-5/final",
        "audit": "Which certificates, signing services, firmware updates and transactions use ECDSA, and how will signatures and verification migrate?",
    },
    "ECDH (classical; NOT quantum-resistant) / NIST SP 800-56A Rev. 3": {
        "purpose": "Elliptic-curve Diffie-Hellman key agreement; not quantum-resistant.",
        "status": "SP 800-56A Rev. 3: Final (April 2018); NIST announced an update in January 2026. NOT a PQC standard.",
        "url": "https://csrc.nist.gov/pubs/sp/800/56/a/r3/final",
        "audit": "Which TLS, VPN, SSH, application and hardware integrations use ECDH, and is migration interoperability tested?",
    },
    "EdDSA / Ed25519 (classical; NOT quantum-resistant) / FIPS 186-5": {
        "purpose": "Edwards-curve digital signatures; Ed25519 is an example. Classical and not quantum-resistant.",
        "status": "FIPS 186-5: Final (February 2023). Confirm specific approved curves and implementation requirements.",
        "url": "https://csrc.nist.gov/pubs/fips/186-5/final",
        "audit": "Are EdDSA dependencies, keys, protocols and acceptance of PQC successor signatures documented?",
    },
    "Finite-field DH (classical; NOT quantum-resistant) / NIST SP 800-56A Rev. 3": {
        "purpose": "Finite-field Diffie-Hellman key agreement; classical public-key mechanism, not quantum-resistant.",
        "status": "SP 800-56A Rev. 3: Final (April 2018); NIST announced an update in January 2026. NOT a PQC standard.",
        "url": "https://csrc.nist.gov/pubs/sp/800/56/a/r3/final",
        "audit": "Where is finite-field DH configured, what data does it protect, and what migration paths and vendor dependencies exist?",
    },
    "FN-DSA / FALCON (in development) / NIST PQC": {
        "purpose": "Additional lattice-based post-quantum digital-signature algorithm selected for standardization.",
        "status": "Selected for FIPS 206; final standard not yet published as of December 2026. Verify latest status on NIST site.",
        "url": "https://csrc.nist.gov/Projects/post-quantum-cryptography/post-quantum-cryptography-standardization",
        "audit": "Do migration plans distinguish finalized signature algorithms from proposed options and monitor vendor updates?",
    },
    "HQC (selected; in development) / NIST PQC": {
        "purpose": "Additional code-based post-quantum key-encapsulation mechanism selected for standardization.",
        "status": "Selected for standardization in March 2025; no final NIST FIPS as of December 2026.",
        "url": "https://csrc.nist.gov/projects/post-quantum-cryptography/post-quantum-cryptography-standardization/selected-algorithms",
        "audit": "Are future KEM options monitored without assuming that an unfinalized specification has already been approved?",
    },
    "AES-128 (symmetric) / FIPS 197": {
        "purpose": "128-bit-key symmetric block cipher. Quantum implications differ from classical RSA/ECC public-key risks.",
        "status": "FIPS 197: Final (updated May 2023). Symmetric reference; NOT a PQC public-key algorithm.",
        "url": "https://csrc.nist.gov/pubs/fips/197/final",
        "audit": "Are key length, data lifetime, encryption modes, key management and threat model appropriate for the required protection?",
    },
    "AES-256 (symmetric) / FIPS 197": {
        "purpose": "256-bit-key symmetric block cipher; generally stronger quantum security margin than AES-128, subject to correct implementation.",
        "status": "FIPS 197: Final (updated May 2023). Symmetric reference; NOT a PQC public-key algorithm.",
        "url": "https://csrc.nist.gov/pubs/fips/197/final",
        "audit": "Are algorithms, key sizes, encryption modes and protection periods documented, and is key lifecycle management effective?",
    },
    "KEM implementation guidance / NIST SP 800-227": {
        "purpose": "Recommendations for secure use of key-encapsulation mechanisms, including properties and integration considerations.",
        "status": "NIST SP 800-227: Final (September 2025). Guidance publication, not an algorithm.",
        "url": "https://csrc.nist.gov/pubs/sp/800/227/final",
        "audit": "Does implementation follow KEM-specific integration, authentication, key-derivation and failure-handling guidance?",
    },
}

# Categories only affect the reference selector. Existing catalogue labels, URLs,
# saved-check formats and the rest of Aurelia remain unchanged.
PQC_REFERENCE_GROUPS = {
    "Post-quantum (final standards)": [
        "ML-KEM / FIPS 203", "ML-DSA / FIPS 204", "SLH-DSA / FIPS 205",
        "LMS / HSS / NIST SP 800-208", "XMSS / XMSS-MT / NIST SP 800-208",
    ],
    "Classical (quantum-vulnerable)": [
        "RSA (classical; NOT quantum-resistant) / NIST SP 800-56B Rev. 2",
        "ECDSA (classical; NOT quantum-resistant) / FIPS 186-5",
        "ECDH (classical; NOT quantum-resistant) / NIST SP 800-56A Rev. 3",
        "EdDSA / Ed25519 (classical; NOT quantum-resistant) / FIPS 186-5",
        "Finite-field DH (classical; NOT quantum-resistant) / NIST SP 800-56A Rev. 3",
    ],
    "Post-quantum (in development)": [
        "FN-DSA / FALCON (in development) / NIST PQC",
        "HQC (selected; in development) / NIST PQC",
    ],
    "Symmetric (comparison)": [
        "AES-128 (symmetric) / FIPS 197", "AES-256 (symmetric) / FIPS 197",
    ],
    "Guidance and background": [
        "PQC transition / NIST IR 8547", "Cryptographic discovery / NIST NCCoE",
        "Crypto agility / NIST CSWP 39", "KEM implementation guidance / NIST SP 800-227",
    ],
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
        raise ValueError("Only pre-approved official reference URLs can be checked")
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
    st.markdown(tr("#### 🔐 PQC Readiness & Standards Verification"))
    st.caption(tr("Public-source references + auditor evidence planning. No infrastructure scans, "
               "AI requests, impact/likelihood changes or automatic compliance assertions."))
    st.warning(tr("PUBLIC DEMO ONLY: Use fictional or public product names. Do not enter "
               "internal crypto inventories, certificates, system identifiers or confidential findings."))

    subtabs = st.tabs([tr("NIST references"), tr("Migration guidance"), tr("Evidence checklist"), tr("Vendor tracker"), tr("AI-ready context")])

    with subtabs[0]:
        group_name = st.selectbox(tr("Algorithm / reference category"), list(PQC_REFERENCE_GROUPS),
                                  key="pqc_reference_group", format_func=tr)
        ref_name = st.selectbox(tr("Cryptographic algorithm / official reference"),
                                PQC_REFERENCE_GROUPS[group_name], key="pqc_reference_by_group", format_func=tr)
        ref = PQC_REFERENCES[ref_name]
        if group_name == "Classical (quantum-vulnerable)":
            st.warning(tr("This is classical, quantum-vulnerable public-key cryptography, NOT PQC. "
                       "Its inclusion helps identify dependencies for a risk-based migration review; "
                       "a published classical standard does NOT establish quantum resistance."))
        elif group_name == "Post-quantum (in development)":
            st.warning(tr("Selected/in-development algorithm: NOT a final NIST standard. "
                       "Check the official NIST page before referencing it in audit work."))
        elif group_name == "Symmetric (comparison)":
            st.info(tr("Symmetric cryptography has a different quantum-risk profile from public-key RSA/ECC. "
                    "Do not infer that AES needs the same kind of PQC migration. Review key sizes, "
                    "use cases and protection periods separately."))
        elif ref_name.startswith(("LMS", "XMSS")):
            st.warning(tr("Stateful hash-based signatures require strict private-key state management. "
                       "State reuse or rollback can invalidate security; they are not general drop-in replacements."))
        st.markdown(tr(f"**Publication/project:** {ref_name}"))
        st.write(tr("**Published status (curated):** " + ref["status"]))
        st.write(tr("**Purpose:** " + ref["purpose"]))
        st.write(tr("**Audit consideration:** " + ref["audit"]))
        st.markdown(tr("Official NIST source: " + ref["url"]))
        st.info(tr("The published status above is a curated reference, not an automatically "
                "parsed live publication status. Confirm revisions and applicability on the official page."))
        if st.button(tr("Check official page availability"), key="pqc_http_check"):
            st.session_state.pqc_last_reachability = (ref_name, official_url_status(ref["url"]))
        last = st.session_state.get("pqc_last_reachability")
        if last and last[0] == ref_name:
            outcome = last[1]
            if outcome["reachable"]:
                st.success(tr(f"Official page reachable (HTTP {outcome['http_status']}) at {outcome['checked_at']} UTC. "
                           "Page contents, revision and applicability were NOT verified automatically."))
            else:
                st.warning(tr(f"Page availability not confirmed (HTTP/result: {outcome['http_status']}). "
                           "Open the official source manually."))
        if st.button(tr("Save PQC reference for review"), key="pqc_ref_save"):
            save_check("PQC reference", ref_name,
                       "Official reference identified; revision, applicability and any compliance require manual review. "
                       + ref["status"], ref["url"], linked)
            st.success(tr("Reference recorded in the existing Saved checks log."))

    with subtabs[1]:
        st.markdown(tr("**PQC transition — official NIST guidance**"))
        st.markdown(tr("- **FIPS 203, 204, 205:** finalized in August 2024."))
        st.markdown(tr("- **NIST IR 8547:** final transition guidance published October 27, 2026."))
        st.markdown(tr("- A **2035 transition target** is discussed in the NIST context; do not treat it "
                    "as a legal deadline for every organization."))
        st.markdown(tr("Official source: https://csrc.nist.gov/pubs/ir/8547/final"))
        st.markdown(tr("Official inventory guidance: https://www.nccoe.nist.gov/applied-cryptography/migration-to-pqc"))
        st.info(tr("Audit question: Does the organization have a risk-based, approved roadmap "
                "covering long-lived sensitive data, prioritization, suppliers, PKI/HSM and crypto agility?"))
        if st.button(tr("Save transition guidance reference"), key="pqc_timeline_save"):
            save_check("PQC transition", "NIST IR 8547 / transition roadmap",
                       "Reference to published NIST transition guidance only; local legal applicability, "
                       "internal migration plan and deadlines NOT verified.",
                       PQC_REFERENCES["PQC transition / NIST IR 8547"]["url"], linked)
            st.success(tr("Transition reference saved, without a compliance assertion."))

    with subtabs[2]:
        st.markdown(tr("**Proposed evidence requests**"))
        st.caption(tr("Mark 'considered' to assemble an audit request list. Checked does NOT mean "
                   "evidence obtained, tested or a control implemented."))
        selected = []
        for code, detail in PQC_EVIDENCE:
            if st.checkbox(tr(f"{code} — {detail}"), key="pqc_evidence_" + code.lower().replace(" ", "_")):
                selected.append((code, detail))
        st.caption(tr(f"{len(selected)} of {len(PQC_EVIDENCE)} evidence topics marked as considered."))
        if selected:
            request_text = "PQC suggested audit evidence to consider (NOT confirmed):\n" + "\n".join(
                f"- {code}: {detail}" for code, detail in selected)
            st.download_button(tr("Download draft evidence request (.txt)"), request_text,
                               file_name="aurelia_pqc_evidence_request.txt", mime="text/plain", key="pqc_evidence_txt")
            if st.button(tr("Save selected evidence topics"), key="pqc_evidence_save"):
                # Save one bounded summary record; never infer successful audit tests.
                save_check("PQC evidence", "Proposed audit evidence checklist",
                           "Topics to consider (NOT verified or obtained): " + "; ".join(x[0] for x in selected),
                           PQC_REFERENCES["Cryptographic discovery / NIST NCCoE"]["url"], linked)
                st.success(tr("Draft checklist summary saved. Not evidence of a control."))
        else:
            st.info(tr("Select topics to prepare a draft request list."))

    with subtabs[3]:
        st.markdown(tr("**Vendor / product documentation tracker**"))
        st.caption(tr("Manual documentation review only. A vendor homepage is NOT evidence "
                   "that a particular hardware/software version supports PQC."))
        with st.form("pqc_vendor_form", clear_on_submit=False):
            vendor = st.selectbox(tr("Vendor"), list(VENDOR_SOURCES), key="pqc_vendor", format_func=tr)
            product = st.text_input(tr("Public product family (fictional or public only)"),
                                    max_chars=95, key="pqc_vendor_product", placeholder=tr("e.g. example HSM or platform"))
            version = st.text_input(tr("Public version / release (optional)"),
                                    max_chars=45, key="pqc_vendor_version")
            assessment = st.selectbox(tr("Document review status"),
                                      ["Not verified", "Official documentation found (manual review)",
                                       "Evidence insufficient / version unclear"], key="pqc_vendor_status", format_func=tr)
            submitted = st.form_submit_button(tr("Save vendor review item"))
        source = VENDOR_SOURCES[vendor]
        if source:
            st.markdown(tr("Vendor documentation starting point: " + source))
        if submitted:
            if not product.strip():
                st.error(tr("Enter a public or fictional product family."))
            else:
                label = f"{vendor} / {product.strip()}" + (f" / {version.strip()}" if version.strip() else "")
                save_check("PQC vendor", label,
                           assessment + "; vendor version support and PQC implementation NOT automatically verified",
                           source or "Vendor-specific source must be located", linked)
                st.success(tr("Vendor review recorded. This does NOT confirm PQC readiness."))

    with subtabs[4]:
        st.markdown(tr("**Context to reuse in the existing AI Advisor / AI Audit Program**"))
        st.caption(tr("Only saved PQC references and auditor-marked review topics are included. "
                   "There is no automatic AI call or claim that these are verified internal facts."))
        context = pqc_ai_context(checks, linked)
        st.code(context, language="text")
        st.download_button(tr("Download AI-ready context (.txt)"), context,
                           file_name="aurelia_pqc_ai_context.txt", mime="text/plain", key="pqc_context_txt")
        st.info(tr("To use: copy the context into the Audit Advisor or Audit Program notes for "
                "the PQC audit area, then generate a draft. Keep the human-review warning."))
