"""Aurelia Evidence & Fact-Check Center: curated public sources, no AI calls.

Only pre-approved endpoints and enumerated product IDs are queried. No arbitrary
URL fetching, institutional inventories or auto-changes to risk scoring.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
import json
import re

import requests
import pandas as pd
import streamlit as st

OS_PRODUCTS = {
    "Windows Server": ("windows-server", "https://learn.microsoft.com/en-us/lifecycle/"),
    "Windows": ("windows", "https://learn.microsoft.com/en-us/lifecycle/"),
    "Ubuntu": ("ubuntu", "https://ubuntu.com/about/release-cycle"),
    "Red Hat Enterprise Linux": ("rhel", "https://access.redhat.com/support/policy/updates/errata"),
    "Debian": ("debian", "https://www.debian.org/security/"),
}
CVE_PATTERN = re.compile(r"^CVE-\d{4}-\d{4,}$", re.I)
SOURCE_EOF = "https://endoflife.date/api/v1/products/{}/"
SOURCE_KEV = "https://raw.githubusercontent.com/cisagov/kev-data/develop/known_exploited_vulnerabilities.json"
SOURCE_NVD = "https://services.nvd.nist.gov/rest/json/cves/2.0"

STANDARD_REFERENCES = {
    "NIST CSF 2.0": ("Cybersecurity Framework 2.0", "https://www.nist.gov/cyberframework"),
    "NIST SP 800-53 Rev. 5": ("Security and Privacy Controls", "https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final"),
    "NIST SP 800-61": ("Computer Security Incident Handling", "https://csrc.nist.gov/pubs/sp/800/61/r3/final"),
    "NIST SP 800-52 Rev. 2": ("TLS Guidelines (revision planning announced Nov 2026)", "https://csrc.nist.gov/pubs/sp/800/52/r2/final"),
    "NIST SP 800-57 Part 1": ("Key Management Guidance", "https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final"),
    "IETF RFC 8446": ("Transport Layer Security (TLS) 1.3", "https://www.rfc-editor.org/rfc/rfc8446"),
    "IETF RFC 8996": ("Deprecating TLS 1.0 and TLS 1.1", "https://www.rfc-editor.org/rfc/rfc8996"),
    "CISA KEV": ("Known Exploited Vulnerabilities catalog", "https://www.cisa.gov/known-exploited-vulnerabilities-catalog"),
}


def _get_json(url: str, params=None) -> dict:
    try:
        response = requests.get(url, params=params, timeout=(5, 16),
                                headers={"User-Agent": "Aurelia-Public-Demo/2.4 (research lookup)"})
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict):
            raise ValueError("Source response is not an object")
        return data
    except (requests.RequestException, ValueError) as err:
        raise RuntimeError("Public-source lookup failed: " + str(err)[:170]) from None


@st.cache_data(ttl=6*3600, show_spinner=False)
def fetch_os_product(slug: str) -> dict:
    if slug not in {value[0] for value in OS_PRODUCTS.values()}:
        raise ValueError("Unknown OS product")
    return _get_json(SOURCE_EOF.format(slug))


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_kev() -> dict:
    return _get_json(SOURCE_KEV)


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_nvd(cve: str) -> dict:
    if not CVE_PATTERN.fullmatch(cve):
        raise ValueError("Invalid CVE identifier")
    return _get_json(SOURCE_NVD, {"cveId":cve})


def _parse_date(value):
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def lifecycle_status(entry: dict, today: date | None = None):
    """Use the actual EOL date; 'extended support' is separately labeled."""
    today=today or date.today()
    eol=_parse_date(entry.get("eolFrom"))
    active=_parse_date(entry.get("eoasFrom"))
    extended=_parse_date(entry.get("eoesFrom"))
    if eol is None:
        return "Requires verification"
    if eol <= today:
        return "EOL / verify exceptions"
    if (eol-today).days <= 365:
        return "EOL within 12 months"
    if active and active <= today and (not extended or extended > today):
        return "After active support / check extended"
    return "EOL date in future"


def normalize_checks(value):
    if not isinstance(value, list):
        return []
    result=[]
    for item in value[:80]:
        if not isinstance(item, dict):
            continue
        row={}
        for k in ("category","query","result","checked_at","source","audit_id","notes"):
            v=item.get(k, "")
            row[k]=str(v)[:700] if isinstance(v, (str,int,float)) else ""
        if row["category"] in ("OS lifecycle", "CVE intelligence", "Standards reference"):
            result.append(row)
    return result


def add_checks_to_json(scenario_json: str, checks) -> str:
    obj=json.loads(scenario_json)
    obj["fact_checks"]=normalize_checks(checks)
    return json.dumps(obj,ensure_ascii=False,indent=2)


def load_checks(raw: bytes):
    try:
        obj=json.loads(raw)
    except (ValueError, TypeError):
        return []
    return normalize_checks(obj.get("fact_checks", [])) if isinstance(obj,dict) else []


def _save_check(category, query, result, source, audit_id):
    item={"category":category,"query":query,"result":str(result)[:700],
          "checked_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),
          "source":source,"audit_id":str(audit_id),"notes":""}
    st.session_state.fact_checks=normalize_checks(st.session_state.fact_checks+[item])


def render_fact_center(audits):
    st.subheader("🔎 Evidence & Fact-Check Center")
    st.caption("Public-source checks for audit planning. No AI tokens used. No changes to impact, likelihood or audit year.")
    st.warning("PUBLIC DEMO ONLY: Search product/version names and public CVE IDs. Do not enter internal hostnames, system inventories, vulnerabilities linked to your organization or confidential information.")
    area_options={0:"Not linked to a particular audit"}
    area_options.update({int(a["id"]):f'{a["id"]:02d} · {a["audit_unit"]}' for a in audits})
    linked=st.selectbox("Link check to audit area (optional)",list(area_options),
                        format_func=lambda x:area_options[x],key="fact_linked_audit")
    if "fact_checks" not in st.session_state:
        st.session_state.fact_checks=[]
    sections=st.tabs(["OS lifecycle", "CVE & CISA KEV", "Standards & protocols", "Saved checks"])
    with sections[0]:
        st.markdown("#### Check public OS lifecycle dates")
        st.caption("Source: endoflife.date API v1. Third-party aggregation; confirm with the vendor for formal audit evidence. Extended support and paid arrangements may differ.")
        product=st.selectbox("Operating system",list(OS_PRODUCTS),key="fact_os_product")
        slug,vendor=OS_PRODUCTS[product]
        if st.button("Fetch OS release cycles",key="fact_fetch_os",type="primary"):
            try:
                with st.spinner("Checking public lifecycle data..."):
                    data=fetch_os_product(slug)
                result=data.get("result",{})
                entries=result.get("releases",[]) if isinstance(result,dict) else []
                if not entries:
                    st.warning("Source returned no release details; do not infer support status.")
                else:
                    rows=[]
                    for r in entries:
                        if not isinstance(r,dict):continue
                        rows.append({"Release":r.get("name"),
                           "Active support end":r.get("eoasFrom") or "Not stated",
                           "Extended support end":r.get("eoesFrom") or "Not stated",
                           "EOL":r.get("eolFrom") or "Not stated",
                           "Assessment":lifecycle_status(r)})
                    st.session_state.fact_os_last={"product":product,"rows":rows,
                          "source":SOURCE_EOF.format(slug),"vendor":vendor}
            except (RuntimeError,ValueError) as err:
                st.error(str(err))
        last=st.session_state.get("fact_os_last")
        if last and last.get("product")==product:
            st.dataframe(pd.DataFrame(last["rows"]),hide_index=True,use_container_width=True)
            selected=st.selectbox("Release to record",[r["Release"] for r in last["rows"] if r.get("Release")],key="fact_release")
            chosen=next((r for r in last["rows"] if r["Release"]==selected),None)
            if chosen:
                st.info(f"**{selected}** — {chosen['Assessment']}; EOL: {chosen['EOL']}. Check vendor-specific support terms before an audit conclusion.")
                if st.button("Save lifecycle check",key="fact_os_save"):
                    _save_check("OS lifecycle",product+" "+str(selected),
                          f"EOL: {chosen['EOL']}; active: {chosen['Active support end']}; extended: {chosen['Extended support end']}; status: {chosen['Assessment']}",last["source"],linked)
                    st.success("Saved in this session. Export scenario JSON to preserve it.")
            st.markdown(f"Vendor policy: {last['vendor']}")
        st.caption("Date checked is recorded on save; future 2027–2029 planning requires checking end dates as well as vendor extensions. No live asset inventory is processed.")
    with sections[1]:
        st.markdown("#### CVE detail and known exploitation status")
        cve=st.text_input("Public CVE identifier",value="CVE-2024-3400",max_chars=25,key="fact_cve").strip().upper()
        if st.button("Check CVE and CISA KEV",key="fact_fetch_cve",type="primary"):
            if not CVE_PATTERN.fullmatch(cve):
                st.error("Use a valid public CVE format, e.g. CVE-2024-3400.")
            else:
                try:
                    with st.spinner("Checking public vulnerability sources..."):
                        nvd=fetch_nvd(cve)
                        kev=fetch_kev()
                    vulnerabilities=nvd.get("vulnerabilities") or []
                    obj=(vulnerabilities[0].get("cve") or {}) if vulnerabilities else {}
                    descriptions=obj.get("descriptions") or []
                    english=next((d.get("value","") for d in descriptions if d.get("lang")=="en"),"")
                    kev_item=next((x for x in kev.get("vulnerabilities",[]) if str(x.get("cveID","")).upper()==cve),None)
                    state="Listed in CISA KEV" if kev_item else "Not listed in current CISA KEV feed"
                    summary=(english[:350] or "NVD entry not found") + "; " + state
                    st.session_state.fact_cve_last={"id":cve,"summary":summary,
                        "kev":kev_item,"source":f"https://nvd.nist.gov/vuln/detail/{cve}",
                        "nvd_found":bool(obj)}
                except (RuntimeError,ValueError) as err:
                    st.error(str(err))
        last=st.session_state.get("fact_cve_last")
        if last and last["id"]==cve:
            st.markdown("**NVD synopsis:** "+last["summary"][:600])
            if last["kev"]:
                k=last["kev"]
                st.warning("CISA KEV: " + str(k.get("vulnerabilityName",""))[:180])
                st.write("Date added:",k.get("dateAdded","Unknown"))
                st.write("Required action (CISA catalog):",str(k.get("requiredAction","Not stated"))[:400])
            else:
                st.info("Not in the fetched KEV list. This does NOT establish the CVE is unexploited or unimportant.")
            st.markdown(f"NVD detail: {last['source']}")
            st.markdown("CISA KEV catalog: https://www.cisa.gov/known-exploited-vulnerabilities-catalog")
            if st.button("Save vulnerability check",key="fact_cve_save"):
                _save_check("CVE intelligence",cve,last["summary"],last["source"],linked)
                st.success("Saved in this session. Export scenario JSON to preserve it.")
    with sections[2]:
        st.markdown("#### Authoritative reference directory")
        st.caption("These are curated official documents—not automated claims that their requirements apply to your organization. Publication versions and applicability require reviewer confirmation.")
        item=st.selectbox("Reference",list(STANDARD_REFERENCES),key="fact_standard")
        label,url=STANDARD_REFERENCES[item]
        st.markdown(f"**{item}** — {label}")
        st.markdown(f"Official reference: {url}")
        st.info("Verification status: **Reference identified; content/current edition NOT independently verified by the app**. Open the official source, examine publication date/revisions and document applicability.")
        if st.button("Save reference for review",key="fact_save_standard"):
            _save_check("Standards reference",item,"Official reference identified; content, revision and applicability require manual verification",url,linked)
            st.success("Reference saved; this is not proof of compliance.")
    with sections[3]:
        checks=normalize_checks(st.session_state.fact_checks)
        st.metric("Saved public-source checks",len(checks))
        if checks:
            st.dataframe(pd.DataFrame(checks),hide_index=True,use_container_width=True)
            st.download_button("Download verification log (CSV)",
                    data=pd.DataFrame(checks).to_csv(index=False).encode("utf-8-sig"),
                    file_name="aurelia_fact_checks.csv",mime="text/csv",key="fact_csv")
            st.download_button("Download verification log (JSON)",
                    data=json.dumps(checks,ensure_ascii=False,indent=2),
                    file_name="aurelia_fact_checks.json",mime="application/json",key="fact_json")
            if st.button("Clear saved checks in this session",key="fact_clear"):
                st.session_state.fact_checks=[]
                st.rerun()
        else:
            st.info("No checks saved. Perform a lookup and save the result first.")
        st.caption("Checks persist in the scenario JSON, but are not institutional evidence; revalidate dated findings before using them.")
