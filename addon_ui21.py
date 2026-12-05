"""Additive Streamlit UI: import from app.py after its original tabs render.
Version 2.0 tabs and code remain functional, untouched in their calculations.
"""
from __future__ import annotations
import io
import pandas as pd
import streamlit as st
from ui_i18n import tr
from core import FUNCTIONS, YEARS, plan
from csf import CATEGORIES
from extensions21 import (SUBCATEGORIES, defaults, normalize, suggested_year,
                          export_v21, load_v21)


def render_v21(tab, planned, capacity):
    with tab:
        st.subheader(tr('🧩 Aurelia 2.1 · Enhanced NIST mapping & assurance history'))
        st.caption(tr('ADDITIVE MODULE: original dashboard, scoring, planner, AI and coverage modules have not been replaced.'))
        if 'assurance21' not in st.session_state:
            st.session_state.assurance21=defaults(st.session_state.audits)
        current_map=st.session_state.csf_mapping
        audits=st.session_state.audits
        # When legacy category mappings are edited, remove now-inconsistent subcategory tags
        # only when presenting; do not silently modify stored metadata.
        try:
            normalized=normalize(st.session_state.assurance21,audits,current_map)
        except ValueError:
            normalized=normalize(st.session_state.assurance21,audits)
            st.warning(tr('Some saved subcategories no longer match their mapped parent categories. Review and save the affected audit units.'))

        k1,k2,k3,k4=st.columns(4)
        k1.metric(tr('Audit units'),len(planned))
        k2.metric(tr('Units with extra CSF tags'),sum(bool(normalized[str(x['id'])]['additional_functions']) for x in planned))
        k3.metric(tr('Recorded previous audits'),sum(normalized[str(x['id'])]['last_audit_year'] is not None for x in planned))
        k4.metric(tr('Open recommendations'),sum(normalized[str(x['id'])]['open_recommendations'] for x in planned))

        st.markdown(tr('### Enhanced audit-unit detail'))
        sel_id=st.selectbox(tr('Audit unit to enrich'),options=[r['id'] for r in audits],
                format_func=lambda i:f'{i:02d} · {next(x["audit_unit"] for x in audits if x["id"]==i)}',key='21_detail_audit')
        record=next(x for x in planned if x['id']==sel_id)
        saved=normalized[str(sel_id)]
        active_categories=set(current_map[str(sel_id)])
        st.info(tr(f'**Existing primary CSF function: {record["function"]}** · Risk {record["score"]}/25 · Existing scheduled year {record["year"] or "Unplanned"}. These fields remain controlled by the original modules.'))
        with st.form('enhanced_detail21'):
            left,right=st.columns(2)
            with left:
                extra_funcs=st.multiselect(tr('Additional CSF functions'),
                    options=[f for f in FUNCTIONS if f!=record['function']],
                    default=[f for f in saved['additional_functions'] if f!=record['function']])
                available_subs=[c for c in SUBCATEGORIES if c.rsplit('-',1)[0] in active_categories]
                selected_subs=st.multiselect(tr('Relevant CSF 2.0 subcategories (curated examples)'),
                    options=available_subs,
                    default=[c for c in saved['subcategories'] if c in available_subs],
                    format_func=lambda c:f'{c} · {SUBCATEGORIES[c]}')
                st.caption(tr('To enable other subcategories, first tag the relevant parent category in the existing CSF Gap Analyzer.'))
            with right:
                previous=st.selectbox(tr('Year of previous audit'),
                    options=['Not recorded']+list(range(2026,1999,-1)),
                    index=(0 if saved['last_audit_year'] is None else 2027-saved['last_audit_year']))
                open_rec=st.number_input(tr('Open recommendations'),min_value=0,max_value=999,
                    value=saved['open_recommendations'],step=1)
                status=st.selectbox(tr('Corrective action status'),
                    options=['Not assessed','Open','In progress','Overdue','Closed'],
                    index=['Not assessed','Open','In progress','Overdue','Closed'].index(saved['recommendation_status']))
            explanation=st.text_area(tr('Auditor planning rationale / approval note'),
                value=saved['planning_rationale'],height=90,max_chars=3000,
                help=tr('Explain the proposed timing based on evidence; no AI-generated statements are treated as verified.'))
            apply=st.form_submit_button(tr('✅ Save enhanced information'),type='primary')
        if apply:
            proposed={str(k):dict(v) for k,v in normalized.items()}
            proposed[str(sel_id)]={'additional_functions':extra_funcs,
                     'subcategories':selected_subs,
                     'last_audit_year':None if previous=='Not recorded' else previous,
                     'open_recommendations':int(open_rec),
                     'recommendation_status':status,'planning_rationale':explanation}
            try:
                st.session_state.assurance21=normalize(proposed,audits,current_map)
                st.success(tr('Enhanced metadata saved. Original planning scores and years unchanged.'))
                st.rerun()
            except ValueError as ex:
                st.error(str(ex))

        st.markdown(tr(f'### Planning context across all {len(planned)} audit units'))
        table=[]
        for r in planned:
            m=normalized[str(r['id'])]
            suggestion=suggested_year(r,m,r['year'])
            derived_funcs=[]
            for code in current_map[str(r['id'])]:
                f=CATEGORIES[code][0]
                if f!=r['function'] and f not in derived_funcs:
                    derived_funcs.append(f)
            all_extra=list(dict.fromkeys(m['additional_functions']+derived_funcs))
            table.append({'ID':r['id'],'Audit unit':r['audit_unit'],
                'Primary CSF':r['function'], 'Other functions (incl. category tags)':', '.join(all_extra),
                'CSF categories':', '.join(current_map[str(r['id'])]),
                'CSF subcategories (examples)':', '.join(c for c in m['subcategories'] if c.rsplit('-',1)[0] in current_map[str(r['id'])]),
                'Risk':r['score'],'Last audit':m['last_audit_year'] or 'Not recorded',
                'Open recommendations':m['open_recommendations'], 'Action status':m['recommendation_status'],
                'Planned year':r['year'] or 'Unplanned', 'Priority review':suggestion['priority_review'],
                'Reasoning':suggestion['explanation']})
        frame=pd.DataFrame(table)
        st.dataframe(frame,hide_index=True,use_container_width=True)
        st.caption(tr('Extra CSF functions derived from existing category tags are visualized only. They are NOT changes to the original primary function.'))
        st.markdown(tr('### Explain proposed timing'))
        decision=suggested_year(record,saved,record['year'])
        st.markdown(tr(f'**Existing scheduled year:** {decision["planned_year"] or "Unplanned"}'))
        st.markdown(tr(f'**Review indicator:** {decision["priority_review"]}'))
        st.write(decision['explanation'])
        st.warning(tr('This indicator is advisory only. Previous audit dates and open findings do not silently change the 5×5 score or the capacity-based scheduling algorithm. A revised plan must be approved in the original What-if or Audit Universe modules.'))

        st.divider()
        st.markdown(tr('### Save or restore complete Aurelia 2.1 scenario'))
        v21_export_error=None
        try:
            payload=export_v21(audits,capacity,current_map,st.session_state.auditor_notes,normalized)
        except ValueError as ex:
            payload=None
            v21_export_error=str(ex)
        if payload is not None:
            st.download_button(tr('⬇ Download complete scenario v2.1 (JSON)'),data=payload,
                file_name='aurelia_2_1_complete_scenario.json',mime='application/json',use_container_width=True,
                key='21_export_json')
        else:
            st.error(tr('Please resolve tag inconsistencies before saving a full scenario: '+v21_export_error))
        st.download_button(tr('⬇ Export extended audit plan (CSV)'),data=frame.to_csv(index=False).encode('utf-8-sig'),
                           file_name='aurelia_2_1_extended_plan.csv',mime='text/csv',use_container_width=True,
                           key='21_export_csv')
        uploaded=st.file_uploader(tr('Import full scenario (v1 / v2 / v2.1)'),type=['json'],key='21_import_file')
        if uploaded is not None and st.button(tr('Import complete scenario'),key='21_import_btn'):
            try:
                a,c,m,n,extra=load_v21(uploaded.getvalue())
                st.session_state.audits=a
                st.session_state.capacity=c
                st.session_state.csf_mapping=m
                st.session_state.auditor_notes=n
                st.session_state.assurance21=extra
                st.session_state.ai_results={}
                st.session_state.pending_capacity=c
                st.session_state.revision+=1
                st.success(tr('Scenario imported; original modules retain their calculations.'))
                st.rerun()
            except (ValueError,TypeError,KeyError,UnicodeDecodeError) as ex:
                st.error(tr(f'Cannot load scenario: {ex}'))
        st.caption(tr('Existing v2.0 scenario export remains available in the original sidebar. Only the v2.1 export includes these new fields.'))
        st.caption(tr('NIST source: https://csrc.nist.gov/Projects/cybersecurity-framework/Filters — curated example subcategories are not a complete CSF Core mapping.'))
