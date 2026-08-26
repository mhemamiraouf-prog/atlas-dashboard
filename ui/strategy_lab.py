"""صفحه Strategy Lab - ساخت و تحلیل استراتژی چندپایه (بخش ۱۷ Specification)."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import database, pricing, strategy
from ui.common import render_header, JD


def _default_index(strikes_chain_df, rank, opt_type, s_ref):
    strikes = strikes_chain_df["strike"].tolist()
    n = len(strikes)
    if n == 0:
        return 0
    arr = np.array(strikes)
    atm_idx = int(np.argmin(np.abs(arr - s_ref)))
    if rank == "atm":
        return atm_idx
    step = 1 if rank == "otm" else 3
    idx = atm_idx + step if opt_type == "call" else atm_idx - step
    return max(0, min(n - 1, idx))


def render():
    render_header("🧩 Strategy Lab", "قالب آماده انتخاب کن یا خودت بچین — همه‌چیز از قرارداد واقعی خوانده می‌شود")
    r = st.session_state.risk_free_rate

    hint = st.session_state.get("strategy_lab_hint")
    if hint:
        st.info(hint)
        del st.session_state["strategy_lab_hint"]

    pending = st.session_state.get("pending_strategy_legs")
    if pending:
        st.info(
            f"قرارداد «{pending['leg']['symbol']}» از صفحه دیگر اینجا منتقل شد. "
            f"Dataset «{pending['dataset']}» / نماد «{pending['underlying']}» را زیر انتخاب کن تا در قالب سفارشی اضافه‌اش کنی."
        )

    datasets = database.list_datasets()
    if datasets.empty:
        st.info("ابتدا از صفحه «Data Center» یک فایل وارد کن.")
        return

    default_ds_idx = 0
    default_und_idx = 0
    ds_list = datasets["dataset"].tolist()
    if pending and pending["dataset"] in ds_list:
        default_ds_idx = ds_list.index(pending["dataset"])

    dataset_name = st.selectbox("Dataset", ds_list, index=default_ds_idx, key="strat_dataset")
    underlyings = database.list_underlyings(dataset_name)
    if pending and pending["underlying"] in underlyings:
        default_und_idx = underlyings.index(pending["underlying"])
    underlying = st.selectbox("نماد پایه", underlyings, index=default_und_idx, key="strat_underlying")

    options_df = database.load_data(dataset_name=dataset_name, underlying=underlying)
    underlying_df = database.load_underlying_data(dataset_name=dataset_name, underlying=underlying)

    if options_df.empty:
        st.warning("داده‌ای برای این نماد یافت نشد.")
        return

    quote_dates = sorted(options_df["quote_date"].unique(), reverse=True)
    quote_date = st.selectbox("تاریخ قیمت (Snapshot)", quote_dates, format_func=JD, key="strat_qdate")
    expiries = sorted(options_df[options_df["quote_date"] == quote_date]["expiry"].unique())
    expiry = st.selectbox("سررسید", expiries, format_func=JD, key="strat_expiry")

    chain = options_df[(options_df["quote_date"] == quote_date) & (options_df["expiry"] == expiry)].copy()

    spot_row = underlying_df[underlying_df["quote_date"] == quote_date]
    if not spot_row.empty:
        S_ref = float(spot_row["close"].iloc[0])
    else:
        S_ref = float(chain["strike"].median())
        st.info("قیمت دارایی پایه برای این تاریخ وارد نشده؛ از میانه Strikeها به‌عنوان تقریب استفاده شد.")
    st.metric(f"قیمت دارایی پایه ({underlying})", f"{S_ref:,.0f}")

    chain["underlying_close"] = S_ref
    chain = pricing.enrich_with_greeks(chain, spot_col="underlying_close", r=r)
    calls_chain = chain[chain["option_type"] == "call"].sort_values("strike").reset_index(drop=True)
    puts_chain = chain[chain["option_type"] == "put"].sort_values("strike").reset_index(drop=True)

    template_names = list(strategy.STRATEGY_TEMPLATES.keys())
    default_template_idx = template_names.index("ترکیب سفارشی (خودم قرارداد اضافه می‌کنم)") if pending else 0
    template_name = st.selectbox("قالب استراتژی", template_names, index=default_template_idx)
    template = strategy.STRATEGY_TEMPLATES[template_name]

    sigma_default = float(chain["iv"].dropna().mean()) if chain["iv"].notna().any() else 0.35
    dte_default = int(chain["dte"].iloc[0]) if not chain.empty else 30

    def _fmt_contract(row):
        delta_part = f"  Δ{row['delta']:.2f}" if pd.notna(row.get("delta")) else ""
        return f"{row['strike']:,.0f}  —  قیمت {row['close']:,.1f}{delta_part}   ({row['symbol']})"

    legs = []
    leg_rows_display = []
    greek_contribs = []

    if template is None:
        combined = pd.concat([
            calls_chain.assign(_label="CALL "),
            puts_chain.assign(_label="PUT "),
        ]).reset_index(drop=True)
        if combined.empty:
            st.warning("قراردادی برای این سررسید یافت نشد.")
        else:
            options_list = [f"{r['_label']}{_fmt_contract(r)}" for _, r in combined.iterrows()]

            default_n_legs = 2
            preselect_symbol = None
            if pending and pending["underlying"] == underlying and pending["expiry"] == expiry:
                preselect_symbol = pending["leg"]["symbol"]
                default_n_legs = max(default_n_legs, 1)

            n_legs = st.number_input("تعداد پایه‌ها", min_value=1, max_value=6, value=default_n_legs)
            for i in range(int(n_legs)):
                default_sel_idx = 0
                if i == 0 and preselect_symbol:
                    matches = [idx for idx, s in enumerate(options_list) if f"({preselect_symbol})" in s]
                    if matches:
                        default_sel_idx = matches[0]

                c1, c2, c3 = st.columns([3, 1, 1])
                sel = c1.selectbox(f"قرارداد پایه {i+1}", options_list, index=default_sel_idx, key=f"cust_sym_{i}")
                row = combined.iloc[options_list.index(sel)]
                side = c2.selectbox("جهت", ["buy", "sell"], key=f"cust_side_{i}")
                qty = c3.number_input("تعداد", 1, 50, 1, key=f"cust_qty_{i}")
                legs.append(strategy.Leg(row["option_type"], side, float(row["strike"]), float(row["close"]), int(qty)))
                status = pricing.moneyness_status(row["option_type"], row["strike"], S_ref)
                leg_rows_display.append({
                    "نماد": row["symbol"], "نوع": row["option_type"], "جهت": side,
                    "Strike": row["strike"], "قیمت": row["close"], "تعداد": qty, "وضعیت": status,
                })
                sign = 1 if side == "buy" else -1
                greek_contribs.append({k: row.get(k) for k in ["delta", "gamma", "theta", "vega"]} | {"sign": sign, "qty": qty})
            if pending:
                st.session_state.pending_strategy_legs = None
    else:
        for i, role in enumerate(template):
            sub_chain = calls_chain if role["option_type"] == "call" else puts_chain
            type_fa = "Call" if role["option_type"] == "call" else "Put"
            if sub_chain.empty:
                st.error(f"داده‌ای برای {type_fa} در این سررسید یافت نشد؛ این پایه ساخته نشد.")
                continue
            opts_list = [_fmt_contract(r) for _, r in sub_chain.iterrows()]
            default_idx = _default_index(sub_chain, role["rank"], role["option_type"], S_ref)
            side_fa = "خرید" if role["side"] == "buy" else "فروش"
            c1, c2 = st.columns([3, 1])
            sel = c1.selectbox(
                f"پایه {i+1}: {side_fa} {type_fa}", opts_list,
                index=default_idx, key=f"tmpl_{template_name}_{i}",
            )
            row = sub_chain.iloc[opts_list.index(sel)]
            qty = c2.number_input("تعداد", 1, 50, role.get("qty", 1), key=f"tmpl_qty_{template_name}_{i}")
            legs.append(strategy.Leg(role["option_type"], role["side"], float(row["strike"]), float(row["close"]), int(qty)))
            status = pricing.moneyness_status(role["option_type"], row["strike"], S_ref)
            leg_rows_display.append({
                "نماد": row["symbol"], "نوع": type_fa, "جهت": side_fa,
                "Strike": row["strike"], "قیمت": row["close"], "تعداد": qty, "وضعیت": status,
            })
            sign = 1 if role["side"] == "buy" else -1
            greek_contribs.append({k: row.get(k) for k in ["delta", "gamma", "theta", "vega"]} | {"sign": sign, "qty": qty})

    if legs:
        st.write("**پایه‌های انتخاب‌شده:**")
        st.dataframe(pd.DataFrame(leg_rows_display), use_container_width=True)

        def _net_greek(key):
            vals = [c[key] * c["sign"] * c["qty"] for c in greek_contribs
                    if c.get(key) is not None and not (isinstance(c[key], float) and np.isnan(c[key]))]
            return sum(vals) if vals else None

        net_delta, net_gamma, net_theta, net_vega = (_net_greek(k) for k in ["delta", "gamma", "theta", "vega"])
        if any(v is not None for v in [net_delta, net_gamma, net_theta, net_vega]):
            st.write("**حساسیت‌های خالص کل استراتژی (Net Greeks):**")
            g1, g2, g3, g4 = st.columns(4)
            g1.metric("Δ دلتا خالص", f"{net_delta:,.2f}" if net_delta is not None else "—",
                      help="حساسیت کل استراتژی به تغییر ۱ واحدی قیمت دارایی پایه")
            g2.metric("Γ گاما خالص", f"{net_gamma:,.3f}" if net_gamma is not None else "—",
                      help="نرخ تغییر دلتا نسبت به قیمت دارایی پایه")
            g3.metric("Θ تتا خالص (روزانه)", f"{net_theta:,.1f}" if net_theta is not None else "—",
                      delta=round(net_theta, 1) if net_theta is not None else None, delta_color="normal",
                      help="سود/زیان روزانه استراتژی فقط از گذر زمان (با فرض ثابت ماندن بقیه عوامل)")
            g4.metric("V وگا خالص", f"{net_vega:,.1f}" if net_vega is not None else "—",
                      help="حساسیت کل استراتژی به تغییر ۱ درصدی نوسان ضمنی")

        st.divider()
        c1, c2 = st.columns(2)
        sigma = c1.number_input("نوسان (IV) فرضی برای POP", value=round(sigma_default, 2), step=0.01, format="%.2f")
        dte = c2.number_input("روز تا سررسید", value=dte_default, step=1)

        credit = strategy.net_premium(legs)
        mpl = strategy.max_profit_loss(legs, S_ref)
        be = strategy.breakevens(legs, S_ref)
        pop = strategy.probability_of_profit(legs, S_ref, sigma, dte / 365, r)

        st.subheader("نتایج")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("خالص دریافتی/پرداختی", f"{credit:,.1f}", delta=round(credit, 1), delta_color="normal", help="مثبت = Credit، منفی = Debit")
        m2.metric("حداکثر سود", "نامحدود" if mpl["max_profit_is_unbounded"] else f"{mpl['max_profit']:,.1f}",
                  delta=None if mpl["max_profit_is_unbounded"] else round(mpl["max_profit"], 1), delta_color="normal")
        m3.metric("حداکثر زیان", "نامحدود" if mpl["max_loss_is_unbounded"] else f"{mpl['max_loss']:,.1f}",
                  delta=None if mpl["max_loss_is_unbounded"] else round(mpl["max_loss"], 1), delta_color="normal")
        m4.metric("احتمال سودآوری (POP)", f"{pop*100:,.1f}%" if pop is not None else "—")

        st.write("**نقاط سربه‌سر:**", ", ".join(f"{b:,.0f}" for b in be) if be else "یافت نشد")

        price_range = np.linspace(S_ref * 0.6, S_ref * 1.4, 300)
        payoffs = strategy.payoff_curve(legs, price_range)

        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=price_range, y=np.where(payoffs >= 0, payoffs, 0), mode="lines",
            line=dict(width=0), fill="tozeroy", fillcolor="rgba(34,197,94,0.15)", showlegend=False, hoverinfo="skip",
        ))
        fig.add_trace(go.Scatter(
            x=price_range, y=np.where(payoffs < 0, payoffs, 0), mode="lines",
            line=dict(width=0), fill="tozeroy", fillcolor="rgba(244,63,94,0.15)", showlegend=False, hoverinfo="skip",
        ))
        fig.add_trace(go.Scatter(x=price_range, y=payoffs, mode="lines", name="Payoff",
                                  line=dict(color="#2dd4bf", width=3)))
        fig.add_hline(y=0, line_dash="dash", line_color="#8b96ac")
        fig.add_vline(x=S_ref, line_dash="dot", line_color="#f59e0b", annotation_text="قیمت فعلی")
        fig.update_layout(
            title="نمودار سود/زیان در سررسید (Payoff Diagram)",
            xaxis_title="قیمت دارایی پایه", yaxis_title="سود / زیان", height=450,
            template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font=dict(family="Vazirmatn, Tahoma, sans-serif"),
        )
        st.plotly_chart(fig, use_container_width=True)

    with st.expander("📊 مقایسه سریع همه استراتژی‌ها (با انتخاب پیش‌فرض Strike روی همین سررسید)"):
        comparison_rows = []
        for t_name, t_template in strategy.STRATEGY_TEMPLATES.items():
            if t_template is None:
                continue
            t_legs = []
            ok = True
            for role in t_template:
                sub = calls_chain if role["option_type"] == "call" else puts_chain
                if sub.empty:
                    ok = False
                    break
                idx = _default_index(sub, role["rank"], role["option_type"], S_ref)
                row = sub.iloc[idx]
                t_legs.append(strategy.Leg(role["option_type"], role["side"], float(row["strike"]), float(row["close"]), role.get("qty", 1)))
            if not ok or not t_legs:
                continue
            t_credit = strategy.net_premium(t_legs)
            t_mpl = strategy.max_profit_loss(t_legs, S_ref)
            t_pop = strategy.probability_of_profit(t_legs, S_ref, sigma_default, dte_default / 365, r)
            comparison_rows.append({
                "استراتژی": t_name,
                "Credit/Debit": round(t_credit, 1),
                "حداکثر سود": "نامحدود" if t_mpl["max_profit_is_unbounded"] else round(t_mpl["max_profit"], 1),
                "حداکثر زیان": "نامحدود" if t_mpl["max_loss_is_unbounded"] else round(t_mpl["max_loss"], 1),
                "POP": f"{t_pop*100:.0f}%" if t_pop is not None else "—",
            })
        if comparison_rows:
            st.dataframe(pd.DataFrame(comparison_rows), use_container_width=True, hide_index=True)
        else:
            st.info("برای این سررسید امکان ساخت هیچ‌کدام از استراتژی‌های آماده وجود ندارد (کمبود داده Call یا Put).")
