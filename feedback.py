"""Optional public feedback entry point for Project Aurelia.

Feedback is NOT stored by Streamlit. The submitter deliberately opens a
pre-filled GitHub issue, reviews it, and submits it on GitHub. This avoids
unreliable local files and does not require credentials in Streamlit Secrets.
"""
from __future__ import annotations

from urllib.parse import urlencode

import streamlit as st
from ui_i18n import tr


GITHUB_ISSUES_NEW = "https://github.com/khajdarevic-droid/aurelia-web-demo/issues/new"
CATEGORIES = (
    "Suggestion for improvement",
    "Bug / technical problem",
    "Audit methodology",
    "AI recommendations",
    "Evidence & Fact-Check / PQC",
    "Other",
)


def make_issue_url(category: str, rating: int, message: str, name: str = "") -> str:
    """Generate a GitHub issue link (no data is transmitted until opened)."""
    clean_message = message.strip()
    if not clean_message:
        raise ValueError("Please enter a comment before preparing feedback.")
    if len(clean_message) > 3000:
        raise ValueError("Please shorten the feedback to 3,000 characters.")
    category = category if category in CATEGORIES else "Other"
    rating = max(1, min(5, int(rating)))
    title = f"[Aurelia feedback] {category}"
    body = (
        "Aurelia public demo feedback (fictional/non-confidential content only)\n\n"
        f"Category: {category}\n"
        f"Usefulness rating: {rating}/5\n\n"
        f"Feedback:\n{clean_message}\n"
    )
    if name.strip():
        body += f"\nName (voluntarily provided; public): {name.strip()}\n"
    return GITHUB_ISSUES_NEW + "?" + urlencode({"title": title, "body": body})


def render_feedback() -> None:
    st.subheader(tr("💬 Feedback & Suggestions"))
    st.write(
        tr("Aurelia is an experimental audit planning tool. Your observations, "
        "constructive criticism and ideas for improvement are welcome.")
    )
    st.info(
        tr("Feedback is submitted through a public GitHub issue, not stored inside Aurelia. "
        "A free GitHub account is required to submit an issue. "
        "Do not include private information, passwords, screenshots of internal systems, "
        "or confidential institutional data.")
    )
    with st.form("aurelia_feedback_form", clear_on_submit=False):
        rating = st.radio(
            tr("How useful do you find Aurelia?"), [1, 2, 3, 4, 5],
            index=3, horizontal=True, key="feedback_rating",
         format_func=tr)
        category = st.selectbox(
            tr("Feedback category"), CATEGORIES, key="feedback_category"
        , format_func=tr)
        message = st.text_area(
            tr("Your comments / suggestions"), height=170, max_chars=3000,
            placeholder=tr("What works? What should be improved? (Public, non-confidential feedback only.)"),
            key="feedback_message",
        )
        name = st.text_input(
            tr("Display name (optional; will be public if submitted)"), max_chars=80,
            key="feedback_name",
        )
        prepare = st.form_submit_button(tr("Prepare feedback"), type="primary")

    if prepare:
        try:
            url = make_issue_url(category, rating, message, name)
        except (ValueError, TypeError) as exc:
            st.warning(str(exc))
            st.session_state.pop("aurelia_feedback_issue_url", None)
        else:
            st.session_state.aurelia_feedback_issue_url = url
            st.success(tr("Feedback prepared. Open GitHub below, review the draft and click Submit new issue."))

    if st.session_state.get("aurelia_feedback_issue_url"):
        st.link_button(
            tr("➡ Open prepared feedback on GitHub"),
            st.session_state.aurelia_feedback_issue_url,
            type="primary",
        )
        st.caption(
            tr("This button opens a draft. Nothing has been submitted until you confirm it on GitHub. "
            "GitHub issues are publicly visible.")
        )

    st.divider()
    st.markdown(tr("#### Alternative: simple feedback without a GitHub account"))
    st.write(
        tr("If you prefer not to use GitHub, you can copy your comments and send them "
        "to the person who shared the Aurelia link with you. "
        "No contact details are collected by this demo.")
    )
    if message.strip():
        st.code(
            f"Rating: {rating}/5\nCategory: {category}\n\n{message.strip()}",
            language="text",
        )
