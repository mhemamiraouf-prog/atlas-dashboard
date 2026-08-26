"""صفحه Data Center - Import Data / Datasets / Data Quality (بخش ۲۱ Specification)."""
import os
import tempfile

import streamlit as st
import pandas as pd

from core import database, importer, analytics
from ui.common import render_header, _jalali_date_cols, JD


def render():
    render_header("🗂️ Data Center", "وارد کردن، مدیریت و بررسی کیفیت داده‌های بازار")

    tab_import, tab_datasets, tab_quality = st.tabs(["📥 Import Data", "📦 Datasets", "🔍 Data Quality"])

    with tab_import:
        _render_import()
    with tab_datasets:
        _render_datasets()
    with tab_quality:
        _render_quality()


def _render_import():
    data_type = st.radio(
        "نوع داده:",
        [
            "خروجی مستقیم سایت آپشن‌گر (مثل optionschool / TSETMC)",
            "اطلاعات اختیار معامله - فرمت دستی/ساده",
            "قیمت دارایی پایه (سهام) - فرمت دستی/ساده",
        ],
    )
    dataset_name = st.text_input("نام Dataset (مثلاً: مرداد ۱۴۰۵)", value="")

    quote_date_str = None
    if data_type.startswith("خروجی مستقیم"):
        st.info(
            "این فرمت تاریخ Snapshot را داخل خودش ندارد (چون خروجی لحظه‌ای سایت است). "
            "تاریخی که این خروجی گرفته شده را وارد کنید (شمسی مثل 1405/05/20 یا میلادی)."
        )
        quote_date_str = st.text_input("تاریخ این Snapshot", value="")

    uploaded_file = st.file_uploader("فایل اکسل را انتخاب کنید", type=["xlsx", "xls"])

    ready = uploaded_file is not None and dataset_name.strip() and (
        not data_type.startswith("خروجی مستقیم") or quote_date_str
    )

    if uploaded_file is not None and not dataset_name.strip():
        st.info("لطفاً ابتدا یک نام برای Dataset وارد کنید.")
    elif uploaded_file is not None and data_type.startswith("خروجی مستقیم") and not quote_date_str:
        st.info("لطفاً تاریخ Snapshot را هم وارد کنید.")

    if not ready:
        return

    with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
        tmp.write(uploaded_file.getvalue())
        tmp_path = tmp.name

    try:
        underlying_auto_df = None

        if data_type.startswith("خروجی مستقیم"):
            clean_df, underlying_auto_df, report = importer.import_tse_screener_excel(tmp_path, quote_date_str)
        elif data_type.startswith("اطلاعات اختیار"):
            clean_df, report = importer.import_excel(tmp_path)
        else:
            clean_df, report = importer.import_underlying_excel(tmp_path)

        st.subheader("گزارش اعتبارسنجی")
        c1, c2, c3 = st.columns(3)
        c1.metric("کل ردیف‌های فایل", report["total_rows"])
        c2.metric("ردیف‌های معتبر", report.get("kept_rows", 0))
        c3.metric("ردیف‌های حذف‌شده", report.get("dropped_rows", 0))

        if "detected_mapping" in report:
            st.write("**نگاشت خودکار ستون‌ها:**")
            st.json(report["detected_mapping"])
        if "underlyings_found" in report:
            st.write("**نمادهای پایه یافت‌شده:**", ", ".join(report["underlyings_found"]))
        if "call_count" in report:
            st.write(f"تعداد Call: {report['call_count']} | تعداد Put: {report['put_count']}")

        if report["warnings"]:
            for w in report["warnings"]:
                st.warning(w)

        if report["missing_required_fields"]:
            st.error("این ستون‌های ضروری پیدا نشدند: " + ", ".join(report["missing_required_fields"]))
        elif clean_df is not None:
            st.success(f"{len(clean_df)} ردیف آماده ذخیره است.")
            st.dataframe(_jalali_date_cols(clean_df.head(20), ["quote_date", "expiry"]), use_container_width=True)

            if underlying_auto_df is not None:
                st.write("**قیمت دارایی پایه (به‌صورت خودکار از همین فایل استخراج شد):**")
                st.dataframe(_jalali_date_cols(underlying_auto_df, ["quote_date"]), use_container_width=True)

                parsed_qd = importer.parse_date_value(quote_date_str.strip())
                existing_same_day = database.load_data(
                    dataset_name=dataset_name.strip(), quote_date=str(parsed_qd)
                ) if dataset_name.strip() and parsed_qd else pd.DataFrame()
                if not existing_same_day.empty:
                    st.warning(
                        "برای این تاریخ در این Dataset از قبل داده وارد شده. اگر دوباره ذخیره کنی، "
                        "ردیف‌های تکراری اضافه می‌شود. برای جلوگیری از تکرار، یا نام Dataset را عوض کن "
                        "یا از تب «Datasets» ابتدا آن را حذف کن."
                    )

            if st.button("✅ تأیید و ذخیره در دیتابیس"):
                if data_type.startswith("خروجی مستقیم"):
                    n1 = database.save_dataframe(clean_df, dataset_name.strip(), replace_existing=False)
                    n2 = database.save_underlying_dataframe(underlying_auto_df, dataset_name.strip(), replace_existing=False)
                    st.success(f"{n1} ردیف اختیار معامله + {n2} ردیف قیمت دارایی پایه در Dataset «{dataset_name}» اضافه شد.")
                elif data_type.startswith("اطلاعات اختیار"):
                    n = database.save_dataframe(clean_df, dataset_name.strip())
                    st.success(f"{n} ردیف با موفقیت در Dataset «{dataset_name}» ذخیره شد.")
                else:
                    n = database.save_underlying_dataframe(clean_df, dataset_name.strip())
                    st.success(f"{n} ردیف با موفقیت در Dataset «{dataset_name}» ذخیره شد.")
    finally:
        os.unlink(tmp_path)


def _render_datasets():
    datasets = database.list_datasets()
    if datasets.empty:
        st.info("هنوز هیچ Datasetای وارد نشده.")
        return

    st.dataframe(_jalali_date_cols(datasets, ["from_date", "to_date"]), use_container_width=True)
    to_delete = st.selectbox("حذف یک Dataset:", ["—"] + datasets["dataset"].tolist())
    if to_delete != "—" and st.button(f"🗑️ حذف «{to_delete}»", type="secondary"):
        database.delete_dataset(to_delete)
        st.success(f"Dataset «{to_delete}» حذف شد.")
        st.rerun()


def _render_quality():
    datasets = database.list_datasets()
    if datasets.empty:
        st.info("هنوز هیچ Datasetای وارد نشده.")
        return

    dataset_name = st.selectbox("Dataset", datasets["dataset"].tolist(), key="dq_dataset")
    options_df = database.load_data(dataset_name=dataset_name)
    if options_df.empty:
        st.info("این Dataset داده‌ای ندارد.")
        return

    report = analytics.data_quality_report(options_df)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("ردیف‌ها", report["rows"])
    c2.metric("نمادهای پایه", report["underlyings"])
    c3.metric("قراردادها", report["contracts"])
    c4.metric("Snapshotها", report["snapshots"])

    c5, c6, c7 = st.columns(3)
    c5.metric("Call", report["calls"])
    c6.metric("Put", report["puts"])
    c7.metric("Data Quality Score", f"{report['quality_score']}%",
              help="میانگین درصد تکمیل‌بودن فیلدهای کلیدی (IV, OI, Volume, Bid, Ask, Close) در این Dataset")

    st.write("**درصد تکمیل بودن هر فیلد (Completeness):**")
    completeness_df = pd.DataFrame([
        {"فیلد": k, "تکمیل‌شده (%)": v, "مقادیر ناقص": report["missing"][k]}
        for k, v in report["completeness_pct"].items()
    ])
    st.dataframe(completeness_df, use_container_width=True, hide_index=True)
