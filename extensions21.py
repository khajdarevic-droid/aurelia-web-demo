"""Aurelia 2.1: optional, additive audit assurance metadata.
Does not alter existing Aurelia 2.0 planning, scoring, AI or CSF modules.
NIST references: NIST CSF 2.0 CSWP 29, Appendix A.
"""
from __future__ import annotations
import json
from core import FUNCTIONS, YEARS, normalize_audits, normalize_capacity, plan
from csf import CATEGORIES, normalize as normalize_mapping
from scenario_v2 import export_v2, load as load_v2, normalize_notes

# Curated examples of CSF 2.0 subcategories (not an exhaustive catalog).
# The descriptions are audit topic hints, not quoted NIST outcome text.
SUBCATEGORIES = {
    'GV.RM-01': 'Risk management objectives',
    'GV.RR-01': 'Cybersecurity responsibilities',
    'GV.OV-01': 'Risk management outcomes reviewed',
    'ID.AM-01': 'Hardware assets inventory',
    'ID.AM-02': 'Systems, software and services inventory',
    'ID.RA-01': 'Vulnerabilities identified and recorded',
    'ID.RA-05': 'Threats, vulnerabilities and impacts assessed',
    'PR.AA-05': 'Access permissions and authorizations',
    'PR.DS-02': 'Protection of data in transit',
    'PR.DS-11': 'Backup management and testing',
    'PR.PS-01': 'Configuration management',
    'PR.PS-02': 'Software maintenance, replacement and removal',
    'PR.PS-04': 'Log record generation',
    'PR.IR-01': 'Network access protection',
    'DE.CM-01': 'Network and network services monitoring',
    'RS.MA-01': 'Incident response plan execution',
    'RC.RP-01': 'Recovery plan execution',
}

DEFAULT_SUBCATS = {
    1:['PR.AA-05','PR.DS-02','PR.IR-01'],
    2:['PR.AA-05','GV.RR-01'],
    3:['ID.RA-01','ID.RA-05','PR.PS-02','ID.AM-02'],
    4:['PR.IR-01','PR.PS-01','DE.CM-01'],
    5:['RS.MA-01'],
    6:['DE.CM-01'],
    7:['PR.DS-02'],
    8:['RC.RP-01'],
    9:['GV.RM-01','GV.OV-01'],
    10:['PR.DS-02'],
    11:['GV.RR-01','GV.OV-01','GV.RM-01'],
    12:['PR.PS-01'],
    13:['ID.AM-01','ID.AM-02','PR.PS-01'],
    14:['PR.PS-01','DE.CM-01'],
    15:['GV.RR-01'],
}

def defaults(audits=None):
    ids = sorted({a["id"] for a in audits}) if audits is not None else list(range(1, 16))
    return {str(i): {'additional_functions':[], 'subcategories':list(DEFAULT_SUBCATS.get(i, [])),
                      'last_audit_year':None, 'open_recommendations':0,
                      'recommendation_status':'Not assessed', 'planning_rationale':''}
            for i in ids}

def normalize(value, audits=None, mapping=None):
    if not isinstance(value,dict):
        raise ValueError('Aurelia 2.1 metadata must be an object.')
    auds = normalize_audits(audits) if audits is not None else None
    known_audits={r['id']:r for r in auds} if auds else {}
    ids = sorted({a['id'] for a in auds}) if auds is not None else sorted(
        set(range(1, 16)) | {int(k) for k in value if str(k).isdigit()})
    result=defaults([{'id': i} for i in ids])
    for i in ids:
        raw=value.get(str(i), {})
        if not isinstance(raw,dict):
            raise ValueError(f'Invalid metadata for audit {i}')
        funcs=raw.get('additional_functions',[])
        subs=raw.get('subcategories',result[str(i)]['subcategories'])
        last=raw.get('last_audit_year')
        recs=raw.get('open_recommendations',0)
        stat=raw.get('recommendation_status','Not assessed')
        rationale=raw.get('planning_rationale','')
        if not isinstance(funcs,list) or any(x not in FUNCTIONS for x in funcs):
            raise ValueError(f'Invalid additional functions for audit {i}')
        if not isinstance(subs,list) or any(x not in SUBCATEGORIES for x in subs):
            raise ValueError(f'Invalid curated CSF subcategories for audit {i}')
        # Cross-category subcategory selection is allowed only if its parent is tagged.
        if mapping is not None:
            parents=set(mapping[str(i)])
            if any(x.rsplit('-',1)[0] not in parents for x in subs):
                raise ValueError(f'Audit {i}: subcategory must belong to a mapped CSF category; update CSF Gap Analyzer mapping first.')
        if last in ('','Not recorded'):
            last=None
        if last is not None and (isinstance(last,bool) or not isinstance(last,int) or not 2000<=last<=2026):
            raise ValueError(f'Invalid last audit year for audit {i}')
        if isinstance(recs,bool) or not isinstance(recs,int) or not 0<=recs<=999:
            raise ValueError(f'Invalid open recommendations for audit {i}')
        if stat not in ('Not assessed','Open','In progress','Overdue','Closed'):
            raise ValueError(f'Invalid recommendation status for audit {i}')
        if not isinstance(rationale,str) or len(rationale)>3000:
            raise ValueError(f'Planning rationale too long for audit {i}')
        primary=known_audits.get(i,{}).get('function')
        result[str(i)]={'additional_functions':list(dict.fromkeys(x for x in funcs if x!=primary)),
                        'subcategories':list(dict.fromkeys(subs)),'last_audit_year':last,
                        'open_recommendations':recs,'recommendation_status':stat,
                        'planning_rationale':rationale}
    return result

def suggested_year(audit, meta, scheduled_year):
    """Explain existing plan; advisory only, never overwrite original scheduling."""
    score=int(audit['score'])
    last=meta['last_audit_year']
    open_count=meta['open_recommendations']
    status=meta['recommendation_status']
    reasons=[f'Inherent risk {score}/25 ({audit["band"]})']
    if open_count:
        reasons.append(f'{open_count} open recommendation(s)')
    if status=='Overdue':
        reasons.append('overdue corrective actions')
    if last is not None:
        reasons.append(f'last audit {last}')
    else:
        reasons.append('prior audit year not recorded')
    if audit['fixed_year']!='Auto':
        reasons.append(f'fixed-year requirement {audit["fixed_year"]}')
    if meta['planning_rationale'].strip():
        reasons.append('auditor rationale recorded')
    recommendation=('Early review / reassess priority' if status=='Overdue' or (open_count and score>=15)
                    else 'Follow risk-based schedule; validate mandatory cycles')
    return {'planned_year': scheduled_year, 'priority_review':recommendation,
            'explanation':'; '.join(reasons)+'. Capacity and mandatory audits remain decisive.'}

def export_v21(audits, capacity, mapping, notes, metadata):
    clean_map=normalize_mapping(mapping)
    clean_meta=normalize(metadata,audits,clean_map)
    base=json.loads(export_v2(audits,capacity,clean_map,notes))
    base['schema_version']=3
    base['project_version']='2.1'
    base['assurance_metadata']=clean_meta
    return json.dumps(base,ensure_ascii=False,indent=2)

def load_v21(raw):
    if len(raw)>750_000:
        raise ValueError('Scenario exceeds 750 KB.')
    d=json.loads(raw.decode('utf-8'))
    if not isinstance(d,dict):
        raise ValueError('Scenario must be a JSON object.')
    if d.get('schema_version') in (1,2):
        a,c,m,n=load_v2(raw)
        return a,c,m,n,normalize(defaults(a),a,m)
    if d.get('schema_version')!=3:
        raise ValueError('Expected Aurelia scenario v1, v2 or v3.')
    a=normalize_audits(d['audits'])
    c=normalize_capacity(d['capacity'])
    m=normalize_mapping(d.get('csf_mapping',{}))
    n=normalize_notes(d.get('auditor_notes',{}))
    meta=normalize(d.get('assurance_metadata',{}),a,m)
    return a,c,m,n,meta
