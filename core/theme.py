"""
تم اختصاصی داشبورد - حل مشکل بهم‌ریختگی فونت فارسی/انگلیسی با فونت وزیرمتن
(Vazirmatn) که دقیقاً برای همین منظور طراحی شده (ترکیب حروف لاتین Roboto با
حروف فارسی به‌صورت یکپارچه)، به‌علاوه یک ظاهر تیره الهام‌گرفته از داشبوردهای
مالی/معاملاتی با رنگ‌بندی سبز/قرمز برای سود/زیان.
"""
import streamlit as st

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Vazirmatn:wght@300;400;500;600;700;800&display=swap');

:root {
    --bg-main: #0b0f19;
    --bg-card: #141a26;
    --bg-card-hover: #1a2233;
    --border-color: #262f42;
    --text-primary: #e8ecf4;
    --text-secondary: #8b96ac;
    --primary: #2dd4bf;
    --primary-hover: #14b8a6;
    --success: #22c55e;
    --danger: #f43f5e;
    --warning: #f59e0b;
}

/* --- فونت یکپارچه برای همه‌جا (حل بهم‌ریختگی فارسی/انگلیسی) --- */
html, body, [class*="css"], .stMarkdown, .stText, p, span, div, label,
input, textarea, select, button, h1, h2, h3, h4, h5, h6 {
    font-family: 'Vazirmatn', Tahoma, sans-serif !important;
}

/* --- جهت راست‌به‌چپ برای کل برنامه --- */
[data-testid="stAppViewContainer"], [data-testid="stSidebar"], .main {
    direction: rtl;
}
[data-testid="stAppViewContainer"] { background-color: var(--bg-main); }
[data-testid="stSidebar"] {
    background-color: #0e1420;
    border-left: 1px solid var(--border-color);
}
[data-testid="stHeader"] { background-color: transparent; }

/* اعداد و نمادهای انگلیسی داخل متن به‌صورت طبیعی و خوانا نمایش داده شوند
   (الگوریتم دوجهته یونیکد با فونت وزیرمتن به‌درستی این را مدیریت می‌کند) */
p, span, label, .stMarkdown, div[data-testid="stMetricValue"] {
    unicode-bidi: plaintext;
}

/* --- مخفی کردن فوتر پیش‌فرض Streamlit --- */
footer, #MainMenu { visibility: hidden; }

/* --- عنوان‌ها --- */
h1, h2, h3 {
    font-weight: 700 !important;
    color: var(--text-primary) !important;
}
h1 { border-bottom: 2px solid var(--border-color); padding-bottom: 0.5rem; }

/* --- کارت‌های Metric (سود/زیان و آمار) --- */
div[data-testid="stMetric"] {
    background: linear-gradient(145deg, var(--bg-card), var(--bg-card-hover));
    border: 1px solid var(--border-color);
    border-radius: 14px;
    padding: 16px 18px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.25);
    transition: border-color 0.15s ease;
}
div[data-testid="stMetric"]:hover { border-color: var(--primary); }
div[data-testid="stMetricLabel"] { color: var(--text-secondary) !important; font-size: 0.85rem !important; }
div[data-testid="stMetricValue"] { color: var(--text-primary) !important; font-weight: 700 !important; }
div[data-testid="stMetricDelta"] svg { transform: scaleX(-1); } /* جهت فلش برای راست‌به‌چپ */

/* --- دکمه‌ها --- */
.stButton > button, .stDownloadButton > button {
    background-color: var(--primary) !important;
    color: #06251f !important;
    border: none !important;
    border-radius: 10px !important;
    font-weight: 600 !important;
    padding: 0.5rem 1.2rem !important;
    transition: background-color 0.15s ease, transform 0.1s ease;
}
.stButton > button:hover, .stDownloadButton > button:hover {
    background-color: var(--primary-hover) !important;
    transform: translateY(-1px);
}

/* --- ورودی‌ها (Select/Number/Text) --- */
[data-testid="stSelectbox"] div[data-baseweb="select"],
[data-testid="stNumberInput"] input,
[data-testid="stTextInput"] input {
    background-color: var(--bg-card) !important;
    border-radius: 10px !important;
    border-color: var(--border-color) !important;
    color: var(--text-primary) !important;
}

/* --- Radio نوار ناوبری کناری --- */
[data-testid="stSidebar"] [data-testid="stRadio"] label {
    padding: 6px 10px;
    border-radius: 8px;
    transition: background-color 0.15s ease;
}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {
    background-color: var(--bg-card-hover);
}

/* --- جدول‌ها --- */
[data-testid="stDataFrame"] {
    border: 1px solid var(--border-color);
    border-radius: 10px;
    overflow: hidden;
}

/* --- Expander / Divider --- */
[data-testid="stExpander"] {
    background-color: var(--bg-card);
    border: 1px solid var(--border-color);
    border-radius: 10px;
}
hr { border-color: var(--border-color) !important; }

/* --- هدر برندینگ بالای صفحه --- */
.app-hero {
    background: linear-gradient(120deg, #0f2027 0%, #142b3f 50%, #0b0f19 100%);
    border: 1px solid var(--border-color);
    border-radius: 16px;
    padding: 20px 26px;
    margin-bottom: 22px;
    display: flex;
    align-items: center;
    justify-content: space-between;
}
.app-hero h1 { border: none !important; padding: 0 !important; margin: 0 !important; font-size: 1.6rem !important; }
.app-hero p { color: var(--text-secondary); margin: 4px 0 0 0; font-size: 0.9rem; }
.app-hero .badge {
    background: rgba(45, 212, 191, 0.12);
    color: var(--primary);
    border: 1px solid rgba(45, 212, 191, 0.35);
    border-radius: 999px;
    padding: 4px 14px;
    font-size: 0.8rem;
    font-weight: 600;
    white-space: nowrap;
}

/* --- برچسب سود/زیان سفارشی (برای جدول معاملات و غیره) --- */
.pnl-positive { color: var(--success) !important; font-weight: 700; }
.pnl-negative { color: var(--danger) !important; font-weight: 700; }
</style>
"""


def apply_theme():
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def hero_header(title: str, subtitle: str = "", badge: str = ""):
    """هدر برندینگ زیبا برای بالای هر صفحه، به‌جای st.header ساده."""
    badge_html = f'<span class="badge">{badge}</span>' if badge else ""
    st.markdown(
        f"""
        <div class="app-hero">
            <div>
                <h1>{title}</h1>
                <p>{subtitle}</p>
            </div>
            {badge_html}
        </div>
        """,
        unsafe_allow_html=True,
    )
