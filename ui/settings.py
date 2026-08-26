"""صفحه Settings (بخش ۲۶ Specification)."""
import streamlit as st

from ui.common import render_header


def render():
    render_header("⚙️ Settings", "تنظیمات کلی ATLAS")

    st.subheader("نرخ بدون ریسک (Risk-Free Rate)")
    st.caption("این مقدار به Pricing، Greeks و POP در تمام صفحات (Option Chain، Strategy Lab، Opportunities) منتقل می‌شود.")
    st.session_state.risk_free_rate = st.number_input(
        "نرخ بدون ریسک", min_value=0.0, max_value=1.0,
        value=st.session_state.risk_free_rate, step=0.01, format="%.2f",
        key="rfr_input_settings",
    )

    st.divider()
    st.subheader("وزن‌های پیش‌فرض Opportunity Score")
    st.caption("این وزن‌ها را در همان صفحه «فرصت‌ها» هم می‌توان موقتاً تغییر داد؛ این‌جا مقدار پیش‌فرض کل session است.")
    from core.opportunity import DEFAULT_WEIGHTS
    if st.button("↩️ بازگردانی به وزن‌های پیش‌فرض"):
        st.session_state.opportunity_weights = dict(DEFAULT_WEIGHTS)
        st.success("وزن‌ها بازگردانی شد.")
    st.json(st.session_state.opportunity_weights)
