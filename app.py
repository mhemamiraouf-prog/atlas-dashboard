"""
ATLAS — Iran Options Intelligence
اجرا: streamlit run app.py

این فایل فقط Router سطح بالا است: Theme را اعمال می‌کند، Sidebar را رندر
می‌کند و بر اساس صفحه انتخاب‌شده، ماژول ui/* مربوطه را صدا می‌زند.
Business Logic اینجا نیست (طبق بخش ۲۳ Specification).
"""
import streamlit as st

from core import theme
from ui import common
from ui import dashboard, scanner, opportunities, option_chain, strategy_lab, backtest, analytics, data_center, settings

st.set_page_config(page_title="ATLAS — Iran Options Intelligence", layout="wide", page_icon="🛰️")
theme.apply_theme()
common.init_session_state()

page = common.render_sidebar()

PAGE_RENDERERS = {
    "Dashboard": dashboard.render,
    "Scanner": scanner.render,
    "Opportunities": opportunities.render,
    "Option Chain": option_chain.render,
    "Strategy Lab": strategy_lab.render,
    "Backtest": backtest.render,
    "Analytics": analytics.render,
    "Data Center": data_center.render,
    "Settings": settings.render,
}

PAGE_RENDERERS[page]()
