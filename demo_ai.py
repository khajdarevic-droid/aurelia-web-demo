"""Safe offline example drafts for the PUBLIC demo. No network calls, no AI model.

This module retains the earlier API signatures only so the existing Streamlit
interface can be demonstrated without exposing a local or paid model endpoint.
"""
from __future__ import annotations
import json

DEMO_MODE='Illustrative template (NO live AI)'

def get_models():
    return [DEMO_MODE]

def risk_prompt(audit, notes, schedule):
    return {'kind':'risk', 'audit':audit, 'notes':notes, 'schedule':schedule}

def program_prompt(audit, notes, categories):
    return {'kind':'program', 'audit':audit, 'notes':notes, 'categories':categories}

def generate(model, prompt, timeout=180):
    if model != DEMO_MODE or not isinstance(prompt,dict):
        raise RuntimeError('Only illustrative public-demo templates are enabled.')
    a=prompt['audit']
    name=a['audit_unit']
    scope=a.get('scope','')
    risks=int(a['score'])
    impact=int(a['impact'])
    likelihood=int(a['likelihood'])
    band=a['band']
    if prompt['kind']=='risk':
        schedule=prompt['schedule']
        return f'''# Illustrative risk commentary — NOT live AI

**Audit area:** {name}  
**Illustrative inherent risk:** {impact} × {likelihood} = **{risks}/25 ({band})**  
**Suggested schedule (planning algorithm):** {schedule or 'Not allocated'}

### 1. Risk context
The area may present material cybersecurity exposure if controls relevant to **{name}** are absent or ineffective. This exercise score is not supported by institution-specific evidence.

### 2. Why the score may be plausible — and what is unknown
An impact of **{impact}/5** and likelihood of **{likelihood}/5** were assigned as exercise assumptions. No actual incident frequency, asset criticality or control performance has been verified. A criticality classification must be justified by documented criteria.

### 3. Evidence to request
- Current policies, ownership and control procedures covering: {scope or name}.
- Asset or system inventory and the population to which the controls apply.
- Recent control testing, exceptions and remediation records.
- Risk assessments, action owners, deadlines and evidence of closure.
- Relevant first-line and second-line reporting.

### 4. Challenges to the rating
- Are the asset population and potential consequences clearly defined?
- Is the likelihood based on threat information, vulnerabilities and actual controls?
- Are mitigations effective, or only documented?
- Have prior findings, incidents and material changes been considered?

### 5. Auditor decision checklist
- [ ] Validate the risk criteria and scoring rationale.
- [ ] Obtain evidence and select a representative sample.
- [ ] Verify first-line implementation and second-line oversight.
- [ ] Determine whether the planned audit year is justified.

*This is a deterministic demonstration template, not a model-generated risk assessment or evidence of any finding.*'''
    cats=', '.join(f"{c.get('code','')} {c.get('category','')}" for c in prompt.get('categories',[]))
    return f'''# Illustrative audit work program — NOT live AI

## Objective
Assess the design and operating effectiveness of controls relevant to **{name}**, subject to confirming applicable requirements.

## Scope
{scope or name}. Define systems, organizations, period and exclusions before testing.

## Potential risk statements (conditional)
1. Controls may not cover all in-scope systems.
2. Roles and approvals may be unclear or inconsistently applied.
3. Technical security controls may be misconfigured or not maintained.
4. Exceptions may remain open without a documented risk decision.
5. Management monitoring may not identify overdue corrective actions.

## Proposed audit procedures and evidence
1. Obtain the inventory and reconcile it to the defined audit population.
2. Review the applicable policy, standards and procedures.
3. Document process owners and responsibility split across lines of defense.
4. Select a risk-based sample of systems, records and activities.
5. Inspect implementation evidence and actual configurations where authorized.
6. Review security monitoring, exceptions and escalation records.
7. Verify evidence of remediation and independently confirm sample closures.
8. Check reporting to the CISO/risk function where duties require it.
9. Review previous findings and overdue recommendations.
10. Document exceptions, causes, impacts and corroborating evidence.

## NIST CSF 2.0 planning tags
**Primary:** {a['function']}  
**Illustrative categories:** {cats or 'Not assigned'}

## Three lines of defense
- **First line:** System or process owners and IT operations implement and operate controls.
- **Second line:** CISO / independent risk function provides oversight, consistent with documented mandates.
- **Third line:** Internal audit provides independent assurance.

## Limitations
This is a **demonstration template**, not a complete audit work program, not verified legal guidance and not a live generative AI result. Confirm criteria, evidence, technical scope, authorization and sampling before use.'''
