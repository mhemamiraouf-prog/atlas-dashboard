"""
Componentهای مشترک UI - Sidebar، Header، فرمت‌دهی تاریخ/عدد، و Session State
مرکزی. طبق Specification (بخش ۲۳)، Business Logic اینجا نیست - فقط Rendering
و صداکردن Core/Service.
"""
import streamlit as st
import pandas as pd

from core import database, importer

try:
    from streamlit_option_menu import option_menu
    HAS_OPTION_MENU = True
except ImportError:
    HAS_OPTION_MENU = False

JD = importer.to_jalali_str

APP_NAME = "ATLAS"
APP_TAGLINE = "Iran Options Intelligence"

NAV_PAGES = [
    "Dashboard", "Scanner", "Opportunities", "Option Chain",
    "Strategy Lab", "Backtest", "Analytics", "Data Center", "Settings",
]
NAV_LABELS_FA = {
    "Dashboard": "داشبورد",
    "Scanner": "اسکنر",
    "Opportunities": "فرصت‌ها",
    "Option Chain": "زنجیره اختیار",
    "Strategy Lab": "استراتژی لب",
    "Backtest": "بک‌تست",
    "Analytics": "آنالیتیکس",
    "Data Center": "مرکز داده",
    "Settings": "تنظیمات",
}
NAV_ICONS = [
    "speedometer2", "radar", "stars", "link-45deg",
    "puzzle", "arrow-repeat", "graph-up", "folder2-open", "gear",
]

RISK_FREE_RATE_DEFAULT = 0.20


def _jalali_date_cols(df: pd.DataFrame, cols) -> pd.DataFrame:
    """نسخه‌ای از DataFrame با ستون‌های تاریخ تبدیل‌شده به شمسی، فقط برای نمایش."""
    out = df.copy()
    for c in cols:
        if c in out.columns:
            out[c] = out[c].apply(JD)
    return out


def init_session_state():
    if "risk_free_rate" not in st.session_state:
        st.session_state.risk_free_rate = RISK_FREE_RATE_DEFAULT
    if "opportunity_weights" not in st.session_state:
        from core.opportunity import DEFAULT_WEIGHTS
        st.session_state.opportunity_weights = dict(DEFAULT_WEIGHTS)
    if "pending_strategy_legs" not in st.session_state:
        st.session_state.pending_strategy_legs = None
    if "active_page" not in st.session_state:
        st.session_state.active_page = "Dashboard"


def render_sidebar() -> str:
    """Sidebar ناوبری اصلی ATLAS. خروجی: نام صفحه انتخاب‌شده (انگلیسی، کلید داخلی)."""
    with st.sidebar:
        st.markdown(
            f"""
            <div style="text-align:center; padding: 10px 0 16px 0;">
                <div style="font-size:1.8rem;">🛰️</div>
                <div style="font-size:1.3rem; font-weight:800; color:#e8ecf4; letter-spacing:0.05em;">{APP_NAME}</div>
                <div style="font-size:0.72rem; color:#8b96ac;">{APP_TAGLINE}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        labels = [NAV_LABELS_FA[p] for p in NAV_PAGES]
        if HAS_OPTION_MENU:
            default_index = NAV_PAGES.index(st.session_state.active_page)
            selected_label = option_menu(
                menu_title=None,
                options=labels,
                icons=NAV_ICONS,
                default_index=default_index,
                styles={
                    "container": {"padding": "0!important", "background-color": "transparent"},
                    "icon": {"color": "#2dd4bf", "font-size": "15px"},
                    "nav-link": {
                        "font-family": "Vazirmatn, Tahoma, sans-serif",
                        "text-align": "right",
                        "margin": "3px 0",
                        "border-radius": "10px",
                        "color": "#e8ecf4",
                        "font-size": "0.92rem",
                    },
                    "nav-link-selected": {
                        "background-color": "rgba(45, 212, 191, 0.14)",
                        "color": "#2dd4bf",
                        "font-weight": "700",
                    },
                },
            )
            page = NAV_PAGES[labels.index(selected_label)]
        else:
            selected_label = st.radio("بخش موردنظر:", labels, label_visibility="collapsed",
                                       index=NAV_PAGES.index(st.session_state.active_page))
            page = NAV_PAGES[labels.index(selected_label)]

        st.session_state.active_page = page

        st.divider()
        with st.expander("⚙️ نرخ بدون ریسک"):
            st.session_state.risk_free_rate = st.number_input(
                "نرخ بدون ریسک فرضی (Greeks/POP)", 0.0, 1.0,
                value=st.session_state.risk_free_rate, step=0.01, format="%.2f",
                key="rfr_input_sidebar",
            )

        st.divider()
        datasets = database.list_datasets()
        st.caption("وضعیت بازار")
        if datasets.empty:
            st.caption("🔴 داده‌ای وارد نشده")
        else:
            last_update = datasets["to_date"].max()
            st.caption(f"🟢 {len(datasets)} Dataset فعال")
            st.caption(f"آخرین به‌روزرسانی: {JD(last_update)}")

    return page


def render_header(title: str, subtitle: str = "", badge: str = ""):
    """Header بالای هر صفحه (از theme.hero_header استفاده می‌کند)."""
    from core import theme
    theme.hero_header(title, subtitle, badge)


def dataset_picker(key_prefix: str, with_underlying: bool = True):
    """
    Selectorهای مشترک Dataset/Underlying که در چند صفحه استفاده می‌شوند.
    Returns: (dataset_name, underlying یا None) — هرکدام که داده نداشته باشد None است.
    """
    datasets = database.list_datasets()
    if datasets.empty:
        st.info("هنوز هیچ داده‌ای وارد نشده. ابتدا از صفحه «مرکز داده» یک فایل وارد کنید.")
        return None, None

    dataset_name = st.selectbox("Dataset", datasets["dataset"].tolist(), key=f"{key_prefix}_dataset")
    if not with_underlying:
        return dataset_name, None

    underlyings = database.list_underlyings(dataset_name)
    if not underlyings:
        st.warning("این Dataset هیچ نماد پایه‌ای ندارد.")
        return dataset_name, None
    underlying = st.selectbox("نماد پایه", underlyings, key=f"{key_prefix}_underlying")
    return dataset_name, underlying


def fmt_num(v, decimals=1, suffix=""):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return "—"
    return f"{v:,.{decimals}f}{suffix}"
