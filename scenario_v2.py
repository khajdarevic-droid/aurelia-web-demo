"""Backward-compatible scenarios: v1 or v2, adds explicit NIST mapping and notes."""
from __future__ import annotations
import json
from core import normalize_audits, normalize_capacity, import_scenario, defaults as audit_defaults
from csf import normalize as normalize_mapping, defaults as mapping_defaults

def normalize_notes(value):
    if not isinstance(value,dict):
        raise ValueError('Notes must be a JSON object.')
    result={}
    # Include every built-in audit, including newer defaults such as PQC (#16).
    # Keep historic IDs for backwards compatibility with older scenario exports.
    default_ids = {int(a["id"]) for a in audit_defaults()}
    supplied_ids = {int(k) for k in value if str(k).isdigit() and 1 <= int(k) <= 100000}
    for i in sorted(default_ids | set(range(1, 16)) | supplied_ids):
        note=value.get(str(i),'')
        if not isinstance(note,str) or len(note)>5000:
            raise ValueError(f'Notes for unit {i} must be text of at most 5,000 characters.')
        result[str(i)]=note
    return result

def export_v2(audits,capacity,mapping,notes):
    return json.dumps({'schema_version':2,'project':'Aurelia','audits':normalize_audits(audits),
        'capacity':{str(k):v for k,v in normalize_capacity(capacity).items()},
        'csf_mapping':normalize_mapping(mapping),'auditor_notes':normalize_notes(notes)},
        ensure_ascii=False,indent=2)

def load(raw):
    if len(raw)>750_000:
        raise ValueError('Scenario exceeds 750 KB.')
    parsed=json.loads(raw.decode('utf-8'))
    if not isinstance(parsed,dict):
        raise ValueError('Scenario must be an object.')
    if parsed.get('schema_version')==1:
        audits,capacity=import_scenario(raw)
        return audits,capacity,mapping_defaults(audits),normalize_notes({str(a['id']): '' for a in audits})
    if parsed.get('schema_version')!=2:
        raise ValueError('Unsupported scenario schema. Expected v1 or v2.')
    audits = normalize_audits(parsed['audits'])
    mapping = normalize_mapping({**mapping_defaults(audits), **parsed.get('csf_mapping', {})})
    notes = normalize_notes({**{str(a['id']): '' for a in audits}, **parsed.get('auditor_notes', {})})
    return audits, normalize_capacity(parsed['capacity']), mapping, notes
