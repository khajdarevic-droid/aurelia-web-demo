"""Backward-compatible scenarios: v1 or v2, adds explicit NIST mapping and notes."""
from __future__ import annotations
import json
from core import normalize_audits, normalize_capacity, import_scenario
from csf import normalize as normalize_mapping, defaults as mapping_defaults

def normalize_notes(value):
    if not isinstance(value,dict):
        raise ValueError('Notes must be a JSON object.')
    result={}
    for i in range(1,16):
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
        return audits,capacity,mapping_defaults(),normalize_notes({})
    if parsed.get('schema_version')!=2:
        raise ValueError('Unsupported scenario schema. Expected v1 or v2.')
    return (normalize_audits(parsed['audits']), normalize_capacity(parsed['capacity']),
            normalize_mapping(parsed.get('csf_mapping',mapping_defaults())),
            normalize_notes(parsed.get('auditor_notes',{})))
