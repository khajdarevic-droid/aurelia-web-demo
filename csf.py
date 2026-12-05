"""NIST CSF 2.0 category catalog (22 categories) and illustrative audit mappings.
Source: NIST CSWP 29, Appendix A, https://doi.org/10.6028/NIST.CSWP.29
The mappings are exercise assumptions, NOT NIST-mandated audit procedures.
"""
CATEGORIES = {
    'GV.OC': ('Govern', 'Organizational Context'),
    'GV.RM': ('Govern', 'Risk Management Strategy'),
    'GV.RR': ('Govern', 'Roles, Responsibilities, and Authorities'),
    'GV.PO': ('Govern', 'Policy'),
    'GV.OV': ('Govern', 'Oversight'),
    'GV.SC': ('Govern', 'Cybersecurity Supply Chain Risk Management'),
    'ID.AM': ('Identify', 'Asset Management'),
    'ID.RA': ('Identify', 'Risk Assessment'),
    'ID.IM': ('Identify', 'Improvement'),
    'PR.AA': ('Protect', 'Identity Management, Authentication, and Access Control'),
    'PR.AT': ('Protect', 'Awareness and Training'),
    'PR.DS': ('Protect', 'Data Security'),
    'PR.PS': ('Protect', 'Platform Security'),
    'PR.IR': ('Protect', 'Technology Infrastructure Resilience'),
    'DE.CM': ('Detect', 'Continuous Monitoring'),
    'DE.AE': ('Detect', 'Adverse Event Analysis'),
    'RS.MA': ('Respond', 'Incident Management'),
    'RS.AN': ('Respond', 'Incident Analysis'),
    'RS.CO': ('Respond', 'Incident Response Reporting and Communication'),
    'RS.MI': ('Respond', 'Incident Mitigation'),
    'RC.RP': ('Recover', 'Incident Recovery Plan Execution'),
    'RC.CO': ('Recover', 'Incident Recovery Communication'),
}
DEFAULT_MAPPING = {
    1: ['PR.AA','PR.DS','PR.PS','PR.IR'],
    2: ['PR.AA','GV.RR','DE.CM'],
    3: ['ID.RA','ID.AM','PR.PS','ID.IM'],
    4: ['PR.IR','PR.PS','DE.CM'],
    5: ['RS.MA','RS.AN','RS.CO','RS.MI'],
    6: ['DE.CM','DE.AE','RS.AN'],
    7: ['PR.DS','PR.PS','GV.PO'],
    8: ['RC.RP','RC.CO','PR.IR'],
    9: ['GV.SC','GV.RM','GV.OV'],
    10: ['PR.DS','GV.PO','DE.CM'],
    11: ['GV.OC','GV.RM','GV.RR','GV.PO','GV.OV'],
    12: ['GV.SC','PR.PS','ID.RA'],
    13: ['ID.AM','PR.PS'],
    14: ['PR.PS','DE.CM'],
    15: ['PR.AT','GV.RR'],
    16: ['GV.RM', 'GV.PO', 'GV.OV', 'ID.AM', 'ID.RA', 'PR.DS'],
}

def defaults(audits=None):
    result = {str(k): list(v) for k, v in DEFAULT_MAPPING.items()}
    if audits is not None:
        for a in audits:
            result.setdefault(str(a['id']), [])
    return result

def normalize(mapping):
    if not isinstance(mapping,dict):
        raise ValueError('CSF mapping must be a JSON object.')
    result={}
    keys = sorted(set(DEFAULT_MAPPING) | {int(k) for k in mapping if str(k).isdigit()})
    for i in keys:
        values=mapping.get(str(i), DEFAULT_MAPPING.get(i, []))
        if not isinstance(values,list) or len(values)>len(CATEGORIES):
            raise ValueError(f'Invalid category list for audit {i}.')
        if any(not isinstance(x,str) or x not in CATEGORIES for x in values):
            raise ValueError(f'Unknown NIST CSF category for audit {i}.')
        result[str(i)]=list(dict.fromkeys(values))
    return result

def coverage(planned, mapping):
    """Returns category mapping to scheduled audit IDs only; not control compliance."""
    normalized=normalize(mapping)
    assigned={code:[] for code in CATEGORIES}
    for row in planned:
        if row.get('year') is None:
            continue
        for code in normalized.get(str(row['id']), []):
            assigned[code].append(int(row['id']))
    return assigned
