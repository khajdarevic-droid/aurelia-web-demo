"""Aurelia Evidence & Fact-Check Center: curated public sources, no AI calls.

Only pre-approved endpoints and IDs from a verified public catalogue are queried.
No arbitrary URL fetching, institutional inventories or auto-changes to risk scoring.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
import json
import re

import requests
import pandas as pd
import streamlit as st
from ui_i18n import tr

from version_commands import version_guide
from pqc_center import render_pqc_center

# Predefined platform names. A slug is only attempted against the public
# catalogue and its release data; it is NOT a claim that an entry exists.
# Platforms without structured data can still be recorded for vendor review.
OS_PRODUCTS = {
    "Windows Server": ("windows-server", "https://learn.microsoft.com/en-us/lifecycle/"),
    "Windows": ("windows", "https://learn.microsoft.com/en-us/lifecycle/"),
    "Ubuntu": ("ubuntu", "https://ubuntu.com/about/release-cycle"),
    "Red Hat Enterprise Linux": ("rhel", "https://access.redhat.com/support/policy/updates/errata"),
    "Debian": ("debian", "https://www.debian.org/security/"),
    "IBM AIX": ("ibm-aix", "https://www.ibm.com/support/pages/aix-support-lifecycle-information"),
    "IBM PowerVM / VIOS": ("ibm-vios", "https://www.ibm.com/support/pages/powervm-vios-lifecycle-information"),
    "Oracle Solaris": ("oracle-solaris", "https://www.oracle.com/support/lifetime-support/"),
    "Oracle Linux": ("oracle-linux", "https://www.oracle.com/support/lifetime-support/"),
    "Oracle VM Server": ("oracle-vm", "https://www.oracle.com/support/lifetime-support/"),
    "Oracle VM VirtualBox": ("virtualbox", "https://www.virtualbox.org/wiki/Downloads"),
    "Cisco IOS": ("cisco-ios", "https://www.cisco.com/c/en/us/products/eos-eol-listing.html"),
    "Cisco IOS XE": ("cisco-ios-xe", "https://www.cisco.com/c/en/us/products/eos-eol-listing.html"),
    "Cisco NX-OS": ("cisco-nx-os", "https://www.cisco.com/c/en/us/products/eos-eol-listing.html"),
    "Cisco ASA": ("cisco-asa", "https://www.cisco.com/c/en/us/products/eos-eol-listing.html"),
    "Juniper Junos OS": ("junos", "https://support.juniper.net/support/eol/software/junos/"),
    "Juniper Junos OS Evolved": ("junos-evolved", "https://support.juniper.net/support/eol/software/junosevo/"),
    "VMware ESXi": ("esxi", "https://support.broadcom.com/"),
    "VMware vSphere": ("vmware-vsphere", "https://support.broadcom.com/"),
    "Microsoft Hyper-V": ("hyper-v", "https://learn.microsoft.com/en-us/lifecycle/"),
    "Proxmox VE": ("proxmox-ve", "https://pve.proxmox.com/wiki/FAQ"),
    "Red Hat Virtualization": ("red-hat-virtualization", "https://access.redhat.com/support/policy/updates/errata"),
    "Nutanix AHV": ("nutanix-ahv", "https://portal.nutanix.com/"),
    "Citrix Hypervisor / XenServer": ("xenserver", "https://www.xenserver.com/"),
    "KVM / QEMU": ("qemu", "https://www.qemu.org/"),
    "XCP-ng": ("xcp-ng", "https://xcp-ng.org/"),
}
VENDOR_REFERENCES = {
    "IBM": "https://www.ibm.com/support/pages/lifecycle/index.html",
    "Oracle": "https://www.oracle.com/support/lifetime-support/",
    "Cisco": "https://www.cisco.com/c/en/us/products/eos-eol-listing.html",
    "Juniper": "https://support.juniper.net/support/eol/",
    "Microsoft": "https://learn.microsoft.com/en-us/lifecycle/",
    "Red Hat": "https://access.redhat.com/support/policy/updates/errata",
    "Canonical": "https://ubuntu.com/about/release-cycle",
    "Broadcom / VMware": "https://support.broadcom.com/",
    "Proxmox": "https://pve.proxmox.com/wiki/FAQ",
    "Nutanix": "https://portal.nutanix.com/",
    "Citrix / XenServer": "https://www.xenserver.com/",
    "Other / custom": "",
}
SLUG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{0,99}$")
CATALOG_URL = "https://endoflife.date/api/v1/products/"

# Windows 11 build-family to feature-update mapping. This is a curated lookup,
# NOT an online confirmation of a given machine's patch level or support terms.
# Unsupported or unrecognized builds are never guessed from adjacent values.
WINDOWS_11_BUILD_RELEASES = {
    22000: "21h2",
    22621: "22h2",
    22631: "23h2",
    26100: "24h2",
    26200: "25h2",
    26300: "26h2",
}
MICROSOFT_RELEASE_HEALTH = "https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information"


def identify_windows_11_release(build_text: str, edition: str):
    """Identify known Windows 11 GA build families; never infer lifecycle dates.

    Accept 26300, 26300.9974, 10.0.26300 and 10.0.26300.9974.
    Return None for unknown or malformed builds and non-Home/Pro/Enterprise/Education editions.
    """
    raw = str(build_text).strip()
    if not re.fullmatch(r"(?:10\.0\.)?\d{5}(?:\.\d{1,6})?", raw):
        return None
    pieces = raw.split(".")
    build_number = int(pieces[2] if raw.startswith("10.0.") else pieces[0])
    release = WINDOWS_11_BUILD_RELEASES.get(build_number)
    channel = {
        "Home": "w", "Pro": "w", "Enterprise": "e", "Education": "e",
    }.get(edition)
    if not release or not channel:
        return None
    return {"build": build_number, "release": release.upper(),
            "catalog_release": f"11-{release}-{channel}", "edition": edition}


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
    if not SLUG_PATTERN.fullmatch(slug):
        raise ValueError("Invalid product identifier")
    if slug not in {value[0] for value in OS_PRODUCTS.values()}:
        validate_catalog_product(slug, fetch_os_catalog())
    return _get_json(SOURCE_EOF.format(slug))


@st.cache_data(ttl=6*3600, show_spinner=False)
def fetch_os_catalog() -> dict:
    """Discover provider product IDs; fixed endpoint, no user URL is fetched."""
    data = _get_json(CATALOG_URL)
    raw = data.get("result", [])
    if not isinstance(raw, list):
        raise RuntimeError("Public product catalogue has an unexpected structure")
    catalog = {}
    for item in raw[:5000]:
        if isinstance(item, dict):
            slug = str(item.get("name") or item.get("product") or "").lower()
            label = str(item.get("label") or item.get("name") or slug)[:140]
        elif isinstance(item, str):
            slug = item.lower()
            label = item
        else:
            continue
        if SLUG_PATTERN.fullmatch(slug):
            catalog[slug] = label
    if not catalog:
        raise RuntimeError("No usable product entries found in public catalogue")
    return catalog


def validate_catalog_product(slug: str, catalog: dict) -> str:
    """Never construct API URLs from untrusted arbitrary names."""
    if not SLUG_PATTERN.fullmatch(slug) or slug not in catalog:
        raise ValueError("Product is not in the public lifecycle catalogue")
    return slug


def normalize_custom_products(value):
    if not isinstance(value, list):
        return []
    result = []
    seen = set()
    for x in value[:80]:
        if not isinstance(x, dict):
            continue
        name = str(x.get("name") or "").strip()[:120]
        vendor = str(x.get("vendor") or "Other / custom")[:50]
        version = str(x.get("version") or "").strip()[:80]
        slug = str(x.get("slug") or "").lower().strip()
        if not SLUG_PATTERN.fullmatch(slug):
            slug = ""
        if not name or (name.lower(), version.lower()) in seen:
            continue
        seen.add((name.lower(), version.lower()))
        result.append({"name": name, "vendor": vendor, "version": version, "slug": slug})
    return result


def load_custom_products(raw: bytes):
    try:
        obj = json.loads(raw)
    except (ValueError, TypeError):
        return []
    return normalize_custom_products(obj.get("custom_os_products", [])) if isinstance(obj,dict) else []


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
        if row["category"] in ("OS lifecycle", "CVE intelligence", "Standards reference",
                               "PQC reference", "PQC transition", "PQC evidence", "PQC vendor"):
            result.append(row)
    return result


def add_checks_to_json(scenario_json: str, checks, custom_products=None) -> str:
    obj=json.loads(scenario_json)
    obj["fact_checks"]=normalize_checks(checks)
    obj["custom_os_products"]=normalize_custom_products(custom_products)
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
    st.subheader(tr("🔎 Evidence & Fact-Check Center"))
    st.caption(tr("Public-source checks for audit planning. No AI tokens used. No changes to impact, likelihood or audit year."))
    st.warning(tr("PUBLIC DEMO ONLY: Search product/version names and public CVE IDs. Do not enter internal hostnames, system inventories, vulnerabilities linked to your organization or confidential information."))
    area_options={0:"Not linked to a particular audit"}
    area_options.update({int(a["id"]):f'{a["id"]:02d} · {a["audit_unit"]}' for a in audits})
    linked=st.selectbox(tr("Link check to audit area (optional)"),list(area_options),
                        format_func=lambda x:area_options[x],key="fact_linked_audit")
    if "fact_checks" not in st.session_state:
        st.session_state.fact_checks=[]
    sections=st.tabs([tr("OS lifecycle"), tr("CVE & CISA KEV"), tr("Standards & protocols"),
                      tr("🔐 PQC Readiness"), tr("Saved checks")])
    with sections[0]:
        st.markdown(tr("#### Check public OS, network software and hypervisor lifecycles"))
        st.caption(tr("Check indexed public release dates where available. For IBM, Oracle, Cisco, Juniper and many hypervisors, vendor lifecycle policies, software fix levels, hardware models and contracts may need separate manual verification."))
        mode = st.radio(tr("Lookup method"), ["Curated products", "Search public product catalogue", "My added products"], horizontal=True, key="fact_os_method", format_func=tr)
        product = None
        slug = None
        vendor_url = ""
        version_hint = ""
        valid_auto = False
        if mode == "Curated products":
            product = st.selectbox(tr("OS / network platform / hypervisor"), list(OS_PRODUCTS), key="fact_os_product", format_func=tr)
            slug, vendor_url = OS_PRODUCTS[product]
            st.caption(tr("An item on this list is NOT proof that the public catalogue supports automated checking of that product."))
            valid_auto = True
        elif mode == "Search public product catalogue":
            if st.button(tr("Load / refresh product catalogue"), key="fact_load_catalog"):
                try:
                    with st.spinner(tr("Loading product catalogue...")):
                        st.session_state.fact_os_catalog = fetch_os_catalog()
                except (RuntimeError, ValueError) as err:
                    st.error(str(err))
            catalog = st.session_state.get("fact_os_catalog") or {}
            if catalog:
                term = st.text_input(tr("Search product name (e.g., aix, esxi, junos, oracle)"), key="fact_catalog_search").strip().lower()
                matches = [(key, label) for key, label in catalog.items()
                           if term and (term in key or term in label.lower())][:100]
                if matches:
                    slug = st.selectbox(tr("Matching catalogue entry"), [k for k, _ in matches],
                                        format_func=lambda k: f"{catalog[k]} ({k})", key="fact_catalog_pick")
                    product = catalog[slug]
                    valid_auto = True
                    st.caption(tr("This product ID was found in the public catalogue; the returned lifecycle data still requires vendor confirmation."))
                elif term:
                    st.info(tr("No exact public catalogue match. Add the product below for a vendor-based check instead."))
            else:
                st.info(tr("Click Load / refresh product catalogue to search available public product IDs."))
        else:
            items = normalize_custom_products(st.session_state.get("custom_os_products", []))
            if items:
                idx = st.selectbox(tr("Added product"), range(len(items)), format_func=lambda i:
                                   items[i]["name"] + (" — " + items[i]["version"] if items[i]["version"] else ""),
                                   key="fact_custom_pick")
                custom = items[idx]
                product, version_hint = custom["name"], custom["version"]
                vendor_url = VENDOR_REFERENCES.get(custom["vendor"], "")
                st.info(tr("Manually added products are treated as **Requires vendor verification** until matched to a live catalogue entry. No support date is assumed."))
            else:
                st.info(tr("No manually added products yet. Add one using the form below."))
        if product and vendor_url:
            st.markdown(tr(f"Vendor support reference: {vendor_url}"))
        if product:
            custom_vendor = custom["vendor"] if mode == "My added products" and items else ""
            guide = version_guide(product, custom_vendor)
            with st.expander(tr("🖥️ How to check the installed version (read-only commands)"), expanded=True):
                st.caption(tr("Use these commands **on the authorized target device or host**, NOT on the public Aurelia website. They only display version/build information; no commands are executed by Aurelia."))
                if guide["commands"]:
                    st.markdown(tr(f"**Product family:** {guide['family']}  "))
                    st.markdown(tr(f"**Where to run:** {guide['where']}"))
                    if guide["generic"]:
                        st.warning(tr("Product-family match only. Verify command applicability against the exact model, release and vendor guide."))
                    for command, meaning in guide["commands"]:
                        st.code(command, language="powershell" if guide["family"] in ("Windows", "Windows Server", "Microsoft Hyper-V") else "bash")
                        st.caption(tr("Shows: " + meaning))
                    st.markdown(tr("**Command reference:** " + guide["source"]))
                else:
                    st.info(tr("No verified generic command for this product. Consult its vendor guide; do not assume another platform's commands apply."))
                st.warning(tr("Version identification ≠ vendor support verification. Match exact product edition, build, patches, hardware and support contract to official lifecycle notices. Never paste real internal command output or hostnames into this public demo."))
        windows_match = None
        # The optional identifier only uses user-provided public build numbers.
        # It never reads the visitor's OS or executes local commands.
        if product == "Windows" and mode == "Curated products":
            with st.expander(tr("🪟 Identify Windows 11 release from OS Build"), expanded=True):
                st.caption(tr("Enter only a Windows version/build, not a hostname, username or system inventory. "
                           "Use `winver` on the device to confirm the displayed Windows edition and release."))
                win_build = st.text_input(tr("Windows OS Build"), value="", max_chars=32,
                                          placeholder=tr("e.g. 26300.9974"), key="fact_windows_build")
                win_edition = st.selectbox(tr("Windows edition"), ["Pro", "Home", "Enterprise", "Education"],
                                            key="fact_windows_edition", format_func=tr)
                if win_build.strip():
                    windows_match = identify_windows_11_release(win_build, win_edition)
                    if windows_match:
                        st.info(tr(f"Identified: **Windows 11 {windows_match['release']} – {win_edition}** "
                                f"(build family {windows_match['build']}). "
                                f"Catalogue release: **`{windows_match['catalog_release']}`**."))
                        st.caption(tr("This mapping is a curated identification aid, NOT a live vendor check. "
                                   "Fetch public release cycles below to obtain a dated support assessment, "
                                   "then verify the exact edition/build and lifecycle conditions with Microsoft."))
                    else:
                        st.warning(tr("Build/edition not recognized in the curated Windows 11 mapping. "
                                   "Check the output of `winver` and use the Microsoft release documentation. "
                                   "No support status has been inferred."))
                st.markdown(tr("Microsoft release documentation: " + MICROSOFT_RELEASE_HEALTH))
        if valid_auto and slug and st.button(tr("Fetch public release cycles"), key="fact_fetch_os", type="primary"):
            try:
                with st.spinner(tr("Checking indexed public lifecycle data...")):
                    data = fetch_os_product(slug)
                result = data.get("result", {})
                entries = result.get("releases", []) if isinstance(result, dict) else []
                if not entries:
                    st.warning(tr("The source returned no release dates. Verify the product and its exact version with the vendor."))
                else:
                    rows = []
                    for r in entries:
                        if not isinstance(r, dict):
                            continue
                        rows.append({"Release": r.get("name"),
                                     "Active support end": r.get("eoasFrom") or "Not stated",
                                     "Extended support end": r.get("eoesFrom") or "Not stated",
                                     "EOL": r.get("eolFrom") or "Not stated",
                                     "Assessment": lifecycle_status(r)})
                    st.session_state.fact_os_last = {"product": product, "rows": rows,
                        "source": SOURCE_EOF.format(slug), "vendor": vendor_url}
            except (RuntimeError, ValueError) as err:
                st.warning(tr("Automated lifecycle verification unavailable. Use the vendor reference or add the product for a documented manual check. " + str(err)[:160]))
        last = st.session_state.get("fact_os_last")
        if last and product and last.get("product") == product:
            st.dataframe(pd.DataFrame(last["rows"]), hide_index=True, use_container_width=True)
            options = [r["Release"] for r in last["rows"] if r.get("Release")]
            if options:
                match_release = windows_match["catalog_release"] if windows_match else None
                matching_option = next((name for name in options
                                        if str(name).lower() == str(match_release).lower()), None)
                if match_release and not matching_option:
                    st.warning(tr(f"Identified release `{match_release}` is not present in the fetched "
                               "catalogue response. Verify it with Microsoft; no lifecycle status is assumed."))
                selected = st.selectbox(tr("Release to record"), options,
                                        index=options.index(matching_option) if matching_option else 0,
                                        key=f"fact_release_{matching_option}" if matching_option else "fact_release", format_func=tr)
                if matching_option:
                    st.caption(tr("The identified Windows release is preselected for recording. "
                               "Support dates come from the fetched public lifecycle catalogue."))
                chosen = next((r for r in last["rows"] if r["Release"] == selected), None)
                if chosen:
                    st.info(tr(f"**{selected}** — {chosen['Assessment']}; EOL: {chosen['EOL']}. Check vendor-specific terms and paid support before an audit conclusion."))
                    if st.button(tr("Save lifecycle check"), key="fact_os_save"):
                        _save_check("OS lifecycle", product + " " + str(selected),
                            f"EOL: {chosen['EOL']}; active: {chosen['Active support end']}; extended: {chosen['Extended support end']}; status: {chosen['Assessment']}",
                            last["source"], linked)
                        st.success(tr("Saved in this session. Export scenario JSON to preserve it."))
            if last.get("vendor"):
                st.markdown(tr("Vendor reference: " + last["vendor"]))
        if mode == "My added products" and product:
            if st.button(tr("Save vendor review needed"), key="fact_custom_save"):
                _save_check("OS lifecycle", product + (" " + version_hint if version_hint else ""),
                            "Requires vendor verification: no end-of-support date established by this app.",
                            vendor_url or "Vendor reference not provided", linked)
                st.success(tr("Review item saved with status Requires vendor verification."))
        with st.expander(tr("➕ Add a new OS, network platform or hypervisor"), expanded=False):
            st.caption(tr("Register a public product family and version. This does not automatically validate the product or its support dates. Do not enter hostnames or internal inventory information."))
            with st.form("fact_add_custom_form", clear_on_submit=True):
                new_name = st.text_input(tr("Product / OS / hypervisor name"), max_chars=120,
                                         placeholder=tr("e.g., IBM PowerVM VIOS or Oracle VM VirtualBox"))
                new_vendor = st.selectbox(tr("Vendor"), list(VENDOR_REFERENCES), key="fact_custom_vendor", format_func=tr)
                new_version = st.text_input(tr("Public release or version (optional)"), max_chars=80,
                                            placeholder=tr("e.g., 4.1.2 / 7.3 TL4"))
                add_it = st.form_submit_button(tr("Add product to my list"))
            if add_it:
                if not new_name.strip():
                    st.error(tr("Enter the public product name."))
                else:
                    current = normalize_custom_products(st.session_state.get("custom_os_products", []))
                    candidate = {"name": new_name.strip(), "vendor": new_vendor,
                                 "version": new_version.strip(), "slug": ""}
                    updated = normalize_custom_products(current + [candidate])
                    if len(updated) == len(current):
                        st.warning(tr("Already in your product list or maximum of 80 entries reached."))
                    else:
                        st.session_state.custom_os_products = updated
                        st.success(tr("Added. Choose My added products to save a vendor-verification check, or search the public catalogue for this product."))
        st.caption(tr("Saved products and fact checks are included in Export scenario (JSON). No AI tokens are consumed, and audit ratings are never automatically changed."))
    with sections[1]:
        st.markdown(tr("#### CVE detail and known exploitation status"))
        cve=st.text_input(tr("Public CVE identifier"),value="CVE-2024-3400",max_chars=25,key="fact_cve").strip().upper()
        if st.button(tr("Check CVE and CISA KEV"),key="fact_fetch_cve",type="primary"):
            if not CVE_PATTERN.fullmatch(cve):
                st.error(tr("Use a valid public CVE format, e.g. CVE-2024-3400."))
            else:
                try:
                    with st.spinner(tr("Checking public vulnerability sources...")):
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
            st.markdown(tr("**NVD synopsis:** "+last["summary"][:600]))
            if last["kev"]:
                k=last["kev"]
                st.warning(tr("CISA KEV: " + str(k.get("vulnerabilityName",""))[:180]))
                st.write(tr("Date added:"),k.get("dateAdded","Unknown"))
                st.write(tr("Required action (CISA catalog):"),str(k.get("requiredAction","Not stated"))[:400])
            else:
                st.info(tr("Not in the fetched KEV list. This does NOT establish the CVE is unexploited or unimportant."))
            st.markdown(tr(f"NVD detail: {last['source']}"))
            st.markdown(tr("CISA KEV catalog: https://www.cisa.gov/known-exploited-vulnerabilities-catalog"))
            if st.button(tr("Save vulnerability check"),key="fact_cve_save"):
                _save_check("CVE intelligence",cve,last["summary"],last["source"],linked)
                st.success(tr("Saved in this session. Export scenario JSON to preserve it."))
    with sections[2]:
        st.markdown(tr("#### Authoritative reference directory"))
        st.caption(tr("These are curated official documents—not automated claims that their requirements apply to your organization. Publication versions and applicability require reviewer confirmation."))
        item=st.selectbox(tr("Reference"),list(STANDARD_REFERENCES),key="fact_standard", format_func=tr)
        label,url=STANDARD_REFERENCES[item]
        st.markdown(tr(f"**{item}** — {label}"))
        st.markdown(tr(f"Official reference: {url}"))
        st.info(tr("Verification status: **Reference identified; content/current edition NOT independently verified by the app**. Open the official source, examine publication date/revisions and document applicability."))
        if st.button(tr("Save reference for review"),key="fact_save_standard"):
            _save_check("Standards reference",item,"Official reference identified; content, revision and applicability require manual verification",url,linked)
            st.success(tr("Reference saved; this is not proof of compliance."))
    with sections[3]:
        render_pqc_center(linked, _save_check, normalize_checks(st.session_state.fact_checks))
    with sections[4]:
        checks=normalize_checks(st.session_state.fact_checks)
        st.metric(tr("Saved public-source checks"),len(checks))
        if checks:
            st.dataframe(pd.DataFrame(checks),hide_index=True,use_container_width=True)
            st.download_button(tr("Download verification log (CSV)"),
                    data=pd.DataFrame(checks).to_csv(index=False).encode("utf-8-sig"),
                    file_name="aurelia_fact_checks.csv",mime="text/csv",key="fact_csv")
            st.download_button(tr("Download verification log (JSON)"),
                    data=json.dumps(checks,ensure_ascii=False,indent=2),
                    file_name="aurelia_fact_checks.json",mime="application/json",key="fact_json")
            if st.button(tr("Clear saved checks in this session"),key="fact_clear"):
                st.session_state.fact_checks=[]
                st.rerun()
        else:
            st.info(tr("No checks saved. Perform a lookup and save the result first."))
        st.caption(tr("Checks persist in the scenario JSON, but are not institutional evidence; revalidate dated findings before using them."))
