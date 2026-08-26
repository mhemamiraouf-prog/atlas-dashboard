"""صفحه Backtest - شبیه‌سازی روی داده تاریخی واقعی (بخش ۱۹ Specification)."""
import plotly.graph_objects as go
import streamlit as st

from core import database, backtest
from ui.common import render_header, dataset_picker, JD, _jalali_date_cols


def render():
    render_header("🔁 Backtest", "شبیه‌سازی استراتژی روی داده تاریخی واقعی وارد‌شده")
    st.caption("این بخش نیازمند این است که چند Snapshot از تاریخ‌های مختلف برای یک نماد در یک Dataset وارد کرده باشید.")

    dataset_name, underlying = dataset_picker("bt")
    if not dataset_name or not underlying:
        return

    options_df = database.load_data(dataset_name=dataset_name, underlying=underlying)
    underlying_df = database.load_underlying_data(dataset_name=dataset_name, underlying=underlying)

    n_dates = options_df["quote_date"].nunique() if not options_df.empty else 0
    st.metric("تعداد تاریخ‌های موجود (Snapshot)", n_dates)

    if underlying_df.empty:
        st.warning("قیمت دارایی پایه برای این نماد وارد نشده؛ بک‌تست امکان‌پذیر نیست.")
        return
    if n_dates < 2:
        st.warning("برای بک‌تست حداقل به داده چند تاریخ مختلف نیاز است. فقط یک Snapshot موجود است.")
        return

    st.subheader("تعریف استراتژی (بر اساس فاصله درصدی از قیمت روز ورود)")
    strategy_template = st.selectbox(
        "قالب استراتژی",
        ["Iron Condor", "Short Strangle", "Straddle (خرید هم‌زمان Call و Put)"],
    )

    wing_pct = st.slider("فاصله پایه فروخته‌شده از قیمت فعلی (%)", 1, 30, 8) / 100
    protect_pct = st.slider("فاصله پایه پوششی (فقط برای Iron Condor) (%)", wing_pct * 100 + 1, 50, 15) / 100

    if strategy_template == "Iron Condor":
        leg_specs = [
            {"option_type": "put", "side": "buy", "offset_pct": -protect_pct},
            {"option_type": "put", "side": "sell", "offset_pct": -wing_pct},
            {"option_type": "call", "side": "sell", "offset_pct": wing_pct},
            {"option_type": "call", "side": "buy", "offset_pct": protect_pct},
        ]
    elif strategy_template == "Short Strangle":
        leg_specs = [
            {"option_type": "put", "side": "sell", "offset_pct": -wing_pct},
            {"option_type": "call", "side": "sell", "offset_pct": wing_pct},
        ]
    else:
        leg_specs = [
            {"option_type": "call", "side": "buy", "offset_pct": 0.0},
            {"option_type": "put", "side": "buy", "offset_pct": 0.0},
        ]

    c1, c2, c3, c4 = st.columns(4)
    entry_dte = c1.number_input("DTE هدف ورود", value=30, step=1)
    exit_dte = c2.number_input("DTE هدف خروج", value=7, step=1)
    profit_target = c3.number_input("هدف سود (نسبت به Credit/Debit)", value=0.5, step=0.1, format="%.1f")
    stop_loss = c4.number_input("حد ضرر (نسبت به Credit/Debit)", value=2.0, step=0.1, format="%.1f")

    if st.button("▶️ اجرای بک‌تست"):
        trades_df, equity_df, stats = backtest.run_backtest(
            options_df, underlying_df, leg_specs,
            entry_dte=int(entry_dte), exit_dte=int(exit_dte),
            profit_target_pct=profit_target, stop_loss_pct=stop_loss,
        )

        if stats.get("total_trades", 0) == 0:
            st.warning("هیچ معامله‌ای شبیه‌سازی نشد. ممکن است بازه DTE با داده موجود همخوانی نداشته باشد.")
            return

        st.subheader("نتایج بک‌تست")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("تعداد معاملات", stats["total_trades"])
        m2.metric("نرخ برد", f"{stats['win_rate_pct']}%")
        m3.metric("سود/زیان کل", f"{stats['total_pnl']:,.1f}", delta=stats["total_pnl"], delta_color="normal")
        m4.metric("حداکثر افت (Drawdown)", f"{stats['max_drawdown']:,.1f}", delta=stats["max_drawdown"], delta_color="normal")

        m5, m6, m7 = st.columns(3)
        m5.metric("میانگین سود معاملات برنده", f"{stats['avg_win']:,.1f}", delta=stats["avg_win"], delta_color="normal")
        m6.metric("میانگین زیان معاملات بازنده", f"{stats['avg_loss']:,.1f}", delta=stats["avg_loss"], delta_color="normal")
        m7.metric("Profit Factor", stats["profit_factor"] if stats["profit_factor"] else "—")

        fig = go.Figure()
        colors = ["#22c55e" if v >= 0 else "#f43f5e" for v in trades_df["pnl"]]
        equity_display = _jalali_date_cols(equity_df, ["date"])
        fig.add_trace(go.Scatter(x=equity_display["date"], y=equity_display["cum_pnl"],
                                  mode="lines+markers", name="سود/زیان تجمعی",
                                  line=dict(color="#2dd4bf", width=2.5),
                                  marker=dict(color=colors, size=8)))
        fig.add_hline(y=0, line_dash="dash", line_color="#8b96ac")
        fig.update_layout(
            title="منحنی سرمایه (Equity Curve)", height=400,
            template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font=dict(family="Vazirmatn, Tahoma, sans-serif"),
        )
        st.plotly_chart(fig, use_container_width=True)

        st.subheader("جزئیات معاملات")
        trades_display = _jalali_date_cols(trades_df, ["entry_date", "exit_date", "expiry"])
        st.dataframe(trades_display, use_container_width=True)

        csv = trades_df.to_csv(index=False).encode("utf-8-sig")
        st.download_button("⬇️ دانلود CSV معاملات", csv, "backtest_trades.csv", "text/csv")
