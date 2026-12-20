import hashlib
import io
import os
from datetime import datetime

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

# ==============================================================================
# 1. CẤU HÌNH TRANG & GIAO DIỆN XANH NGỌC (TEAL MODERN UI)
# ==============================================================================
st.set_page_config(
    page_title="SaigonFlex BI - Executive Sales & Operations Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

CUSTOM_CSS = """
<style>
    .main { background-color: #F8FAFC; }
    .top-banner {
        background: linear-gradient(135deg, #0F766E 0%, #0D9488 60%, #14B8A6 100%);
        color: white; padding: 16px 22px; border-radius: 14px; margin-bottom: 12px;
        box-shadow: 0 4px 12px rgba(13, 148, 136, 0.18);
    }
    .top-banner h2 { margin: 0; font-size: 1.45rem; font-weight: 700; }
    .top-banner p { margin: 4px 0 0 0; font-size: 0.88rem; opacity: 0.92; }
    .status-bar {
        background-color: #FFFFFF; border-left: 5px solid #0D9488; border-radius: 10px;
        padding: 10px 14px; margin-bottom: 12px; box-shadow: 0 2px 6px rgba(15, 23, 42, 0.05);
        font-size: 0.86rem; color: #334155;
    }
    .badge-teal {
        background-color: #CCFBF1; color: #0F766E; padding: 3px 9px; border-radius: 999px;
        font-weight: 600; font-size: 0.78rem; margin-right: 6px;
    }
    .count-card {
        background: #FFFFFF; border: 1px solid #E2E8F0; border-top: 4px solid #0D9488;
        border-radius: 12px; padding: 10px 12px; text-align: center;
    }
    .count-card .label { font-size: 0.74rem; color: #64748B; font-weight: 600; text-transform: uppercase; }
    .count-card .val { font-size: 1.22rem; font-weight: 800; color: #0F766E; margin: 3px 0; }
    .count-card .sub { font-size: 0.73rem; color: #0D9488; font-weight: 500; }
    .kpi-card {
        background: #FFFFFF; border-radius: 12px; padding: 13px 15px; border: 1px solid #E2E8F0;
        border-left: 5px solid #0D9488; margin-bottom: 8px;
        box-shadow: 0 2px 4px rgba(15, 23, 42, 0.03);
    }
    .kpi-card.secondary { border-left-color: #0284C7; }
    .kpi-card.warning { border-left-color: #D97706; }
    .kpi-card.danger { border-left-color: #DC2626; }
    .kpi-title { font-size: 0.79rem; color: #64748B; font-weight: 600; margin-bottom: 4px; }
    .kpi-value { font-size: 1.38rem; font-weight: 800; color: #0F172A; }
    .kpi-delta-pos { font-size: 0.76rem; color: #059669; font-weight: 600; margin-top: 4px; }
    .kpi-delta-neg { font-size: 0.76rem; color: #DC2626; font-weight: 600; margin-top: 4px; }
    .table-footer {
        background-color: #F1F5F9; border-radius: 6px; padding: 6px 12px;
        font-size: 0.82rem; color: #334155; font-weight: 600; margin-top: -10px; margin-bottom: 14px;
        border-left: 3px solid #0D9488;
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 6px; background-color: #FFFFFF; padding: 6px; border-radius: 12px; border: 1px solid #E2E8F0;
    }
    .stTabs [data-baseweb="tab"] { border-radius: 8px; padding: 8px 12px; font-weight: 600; color: #475569; }
    .stTabs [aria-selected="true"] { background-color: #0D9488 !important; color: #FFFFFF !important; }
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

# ==============================================================================
# 2. CHÍNH SÁCH PHÂN QUYỀN (RBAC), HẠN MỨC & TÁCH BIỆT NHIỆM VỤ (SOD)
# ==============================================================================
ROLE_PERMISSIONS = {
    "Sysadmin": {
        "scope": "System",
        "can_view_cogs": False,
        "can_view_revenue": False,
        "can_approve_finance": False,
        "can_edit_pricing": False,
        "can_manage_users": True,
        "can_view_audit": True,
        "can_run_etl": True,
        "export_row_limit": 100000,
        "watermark_label": "SYSADMIN-AUDIT-ONLY",
    },
    "Director": {
        "scope": "All",
        "can_view_cogs": True,
        "can_view_revenue": True,
        "can_approve_finance": True,
        "can_edit_pricing": True,
        "can_manage_users": False,
        "can_view_audit": True,
        "can_run_etl": False,
        "export_row_limit": 100000,
        "watermark_label": "DIRECTOR-CONFIDENTIAL",
    },
    "Leader": {
        "scope": "Region",
        "can_view_cogs": True,
        "can_view_revenue": True,
        "can_approve_finance": True,
        "can_edit_pricing": False,
        "can_manage_users": False,
        "can_view_audit": False,
        "can_run_etl": False,
        "export_row_limit": 5000,
        "watermark_label": "LEADER-RESTRICTED",
    },
    "Staff": {
        "scope": "Owner",
        "can_view_cogs": False,
        "can_view_revenue": True,
        "can_approve_finance": False,
        "can_edit_pricing": False,
        "can_manage_users": False,
        "can_view_audit": False,
        "can_run_etl": False,
        "export_row_limit": 500,
        "watermark_label": "STAFF-LIMITED-EXPORT",
    },
}

APPROVAL_THRESHOLDS = {
    "leader_max_order_vnd": 200_000_000,
    "dual_approval_min_vnd": 500_000_000,
}

def get_user_perms(role: str) -> dict:
    return ROLE_PERMISSIONS.get(role, ROLE_PERMISSIONS["Staff"])

# ==============================================================================
# 3. HÀM HIỂN THỊ BẢNG KÈM DÒNG TỔNG CỘNG & ĐẾM TỔNG SỐ DÒNG
# ==============================================================================
def render_table_with_summary(df_show: pd.DataFrame, sum_cols=None, label_col=None, caption_text=""):
    total_rows = len(df_show)
    df_display = df_show.copy()

    if sum_cols and total_rows > 0:
        total_row = {}
        for col in df_display.columns:
            if col == label_col:
                total_row[col] = f"TỔNG CỘNG ({total_rows} dòng)"
            elif col in sum_cols:
                total_row[col] = df_display[col].sum()
            elif col == "margin_pct" and "net_revenue" in sum_cols and "gross_profit" in sum_cols:
                tot_rev = df_display["net_revenue"].sum()
                tot_prof = df_display["gross_profit"].sum()
                total_row[col] = (tot_prof / tot_rev * 100) if tot_rev > 0 else 0.0
            else:
                total_row[col] = ""
        df_display = pd.concat([df_display, pd.DataFrame([total_row])], ignore_index=True)

    st.dataframe(df_display, use_container_width=True)
    extra_note = f" — {caption_text}" if caption_text else ""
    footer_html = f'<div class="table-footer">📊 Tổng cộng bảng trên có: <b>{total_rows:,} dòng dữ liệu</b>{extra_note}</div>'
    st.markdown(footer_html, unsafe_allow_html=True)

# ==============================================================================
# 4. HỆ THỐNG XÁC THỰC, PHÊ DUYỆT TÀI KHOẢN & NHẬT KÝ HOẠT ĐỘNG
# ==============================================================================
def hash_password(pw: str) -> str:
    return hashlib.sha256(pw.encode("utf-8")).hexdigest()

USERS_PERSIST_FILE = "users_50_clean.csv"
LOGIN_LOG_FILE = "audit_login_logs.csv"
EXPORT_LOG_FILE = "audit_export_logs.csv"
NEW_SALES_PERSIST_FILE = "uploaded_sales_incremental.csv"
ACTION_TRACK_FILE = "risk_action_tracking.csv"
PRICING_REQ_FILE = "pricing_approval_requests.csv"

def save_incremental_sales(df_new: pd.DataFrame):
    df_save = df_new.copy()
    for col in df_save.columns:
        if str(df_save[col].dtype) == "category":
            df_save[col] = df_save[col].astype(str)
    df_save.to_csv(NEW_SALES_PERSIST_FILE, index=False)

def save_risk_actions():
    st.session_state.risk_actions_db.to_csv(ACTION_TRACK_FILE, index=False)

def save_pricing_requests():
    st.session_state.pricing_requests_db.to_csv(PRICING_REQ_FILE, index=False)

def save_users_db():
    cols_to_save = [
        "user_id", "full_name", "email", "role", "department",
        "manager_id", "assigned_region", "managed_tables", "status", "hire_date",
        "last_access_review"
    ]
    df_save = st.session_state.users_db.copy()
    df_save["status"] = df_save["approval_status"].map({"Approved": "Active", "Pending": "Pending"}).fillna("Inactive/Revoked")
    available_cols = [c for c in cols_to_save if c in df_save.columns]
    df_save[available_cols].to_csv(USERS_PERSIST_FILE, index=False)

def save_audit_logs():
    st.session_state.login_audit_log.to_csv(LOGIN_LOG_FILE, index=False)
    st.session_state.export_audit_log.to_csv(EXPORT_LOG_FILE, index=False)

def init_session_state():
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False
    if "current_user" not in st.session_state:
        st.session_state.current_user = None

    if "users_db" not in st.session_state:
        default_pw = hash_password("123456")
        if os.path.exists(USERS_PERSIST_FILE):
            udf = pd.read_csv(USERS_PERSIST_FILE)
            udf["username"] = udf["user_id"].astype(str).str.lower()
            udf["password_hash"] = default_pw
            if "approval_status" not in udf.columns:
                udf["approval_status"] = udf.get("status", pd.Series("Active", index=udf.index)).map({"Active": "Approved"}).fillna("Pending")
            if "last_access_review" not in udf.columns:
                udf["last_access_review"] = "2026-10-01"
            sys_rows = []
            existing_ids = set(udf["user_id"].values)
            sys_list = [
                ("USR-001", "usr-001", "Nguyễn Quản Trị (Sysadmin DB)", "usr001@saigonflex.vn", "Quản trị Hệ thống & IAM"),
                ("USR-002", "usr-002", "Trần Kỹ Thuật (Sysadmin ETL)", "usr002@saigonflex.vn", "Vận hành ETL & Traffic"),
                ("USR-003", "usr-003", "Lê Kiểm Soát (Sysadmin Audit)", "usr003@saigonflex.vn", "Toàn vẹn Dữ liệu & Audit"),
            ]
            for uid, uname, fname, email, dept in sys_list:
                if uid not in existing_ids:
                    sys_rows.append({
                        "user_id": uid, "username": uname, "full_name": fname, "email": email,
                        "role": "Sysadmin", "department": dept, "manager_id": "NONE",
                        "assigned_region": "All", "managed_tables": "All 10 tables",
                        "status": "Active", "hire_date": "2016-10-01",
                        "last_access_review": "2026-12-01",
                        "password_hash": default_pw, "approval_status": "Approved"
                    })
            if "USR-051" not in existing_ids:
                sys_rows.append({
                    "user_id": "USR-051", "username": "nhanvien_moi", "full_name": "Trần Văn Mới (Chờ duyệt)",
                    "email": "moi.tv@saigonflex.vn", "role": "Staff", "department": "Xử lý Đơn hàng - East",
                    "manager_id": "USR-008", "assigned_region": "East", "managed_tables": "orders, order_items",
                    "status": "Pending", "hire_date": "2026-12-10",
                    "last_access_review": "Chưa rà soát",
                    "password_hash": default_pw, "approval_status": "Pending"
                })
            if sys_rows:
                udf = pd.concat([pd.DataFrame(sys_rows), udf], ignore_index=True)
            st.session_state.users_db = udf
        else:
            st.session_state.users_db = pd.DataFrame([
                {
                    "user_id": "USR-001", "username": "usr-001", "full_name": "Nguyễn Quản Trị (Sysadmin)",
                    "email": "admin@saigonflex.vn", "role": "Sysadmin", "department": "IT & Data",
                    "manager_id": "NONE", "assigned_region": "All", "managed_tables": "All",
                    "status": "Active", "hire_date": "2017-01-01", "last_access_review": "2026-12-01",
                    "password_hash": default_pw, "approval_status": "Approved"
                },
                {
                    "user_id": "USR-051", "username": "nhanvien_moi", "full_name": "Nhân viên Chờ Duyệt",
                    "email": "pending@saigonflex.vn", "role": "Staff", "department": "CSKH",
                    "manager_id": "USR-015", "assigned_region": "West", "managed_tables": "returns",
                    "status": "Pending", "hire_date": "2026-12-12", "last_access_review": "Chưa rà soát",
                    "password_hash": default_pw, "approval_status": "Pending"
                },
            ])

    if "login_audit_log" not in st.session_state:
        if os.path.exists(LOGIN_LOG_FILE):
            st.session_state.login_audit_log = pd.read_csv(LOGIN_LOG_FILE)
        else:
            st.session_state.login_audit_log = pd.DataFrame([
                {
                    "log_id": "LOG-001", "user_id": "USR-001", "full_name": "Nguyễn Quản Trị (Sysadmin DB)",
                    "role": "Sysadmin", "login_time": "2026-12-14 08:00:12", "logout_time": "2026-12-14 11:30:05",
                    "status": "Thành công (Approved)"
                },
                {
                    "log_id": "LOG-002", "user_id": "USR-051", "full_name": "Trần Văn Mới (Chờ duyệt)",
                    "role": "Staff", "login_time": "2026-12-14 09:15:40", "logout_time": "-",
                    "status": "Bị từ chối (Tài khoản Chờ duyệt - Pending)"
                },
            ])

    if "export_audit_log" not in st.session_state:
        if os.path.exists(EXPORT_LOG_FILE):
            st.session_state.export_audit_log = pd.read_csv(EXPORT_LOG_FILE)
        else:
            st.session_state.export_audit_log = pd.DataFrame(columns=[
                "export_id", "user_id", "full_name", "role", "export_type",
                "file_format", "row_count", "watermark", "applied_filters", "export_time"
            ])

    if "uploaded_new_data" not in st.session_state:
        if os.path.exists(NEW_SALES_PERSIST_FILE):
            try:
                loaded_inc = pd.read_csv(NEW_SALES_PERSIST_FILE)
                st.session_state.uploaded_new_data = enrich_sales_features(loaded_inc)
            except Exception:
                st.session_state.uploaded_new_data = pd.DataFrame()
        else:
            st.session_state.uploaded_new_data = pd.DataFrame()

    if "risk_actions_db" not in st.session_state:
        if os.path.exists(ACTION_TRACK_FILE):
            st.session_state.risk_actions_db = pd.read_csv(ACTION_TRACK_FILE)
        else:
            st.session_state.risk_actions_db = pd.DataFrame(columns=[
                "ticket_id", "risk_code", "risk_title", "assigned_role",
                "assignee_name", "deadline", "status", "created_by", "updated_at"
            ])

    if "pricing_requests_db" not in st.session_state:
        if os.path.exists(PRICING_REQ_FILE):
            st.session_state.pricing_requests_db = pd.read_csv(PRICING_REQ_FILE)
        else:
            st.session_state.pricing_requests_db = pd.DataFrame([
                {
                    "req_id": "PRC-001",
                    "item_type": "Bảng giá cước vùng",
                    "target_scope": "East - Tuyến HCM-ĐN",
                    "proposed_change": "+4.5% điều chỉnh nhiên liệu",
                    "order_locked_status": "Đơn chưa quyết toán",
                    "created_by": "USR-008 (Leader)",
                    "status": "Chờ Director duyệt",
                    "approved_by": "-",
                }
            ])

    if "data_mode" not in st.session_state:
        st.session_state.data_mode = "clean"

def log_login_event(user_id, full_name, role, status):
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    new_id = f"LOG-{len(st.session_state.login_audit_log) + 1:03d}"
    new_row = pd.DataFrame([{
        "log_id": new_id, "user_id": user_id, "full_name": full_name,
        "role": role, "login_time": now_str, "logout_time": "-", "status": status
    }])
    st.session_state.login_audit_log = pd.concat([new_row, st.session_state.login_audit_log], ignore_index=True)
    save_audit_logs()

def handle_logout():
    if st.session_state.current_user is not None:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        uid = st.session_state.current_user["user_id"]
        mask = (st.session_state.login_audit_log["user_id"] == uid) & (st.session_state.login_audit_log["logout_time"] == "-")
        if mask.any():
            idx = st.session_state.login_audit_log[mask].index[0]
            st.session_state.login_audit_log.at[idx, "logout_time"] = now_str
            save_audit_logs()
    st.session_state.authenticated = False
    st.session_state.current_user = None
    st.rerun()

# ==============================================================================
# 5. NẠP DỮ LIỆU & PIPELINE XỬ LÝ
# ==============================================================================
def enrich_sales_features(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d["order_date"] = pd.to_datetime(d["order_date"], errors="coerce")
    d = d.dropna(subset=["order_date"])

    d["quantity"] = pd.to_numeric(d["quantity"], errors="coerce").fillna(1).astype("float32")
    d["unit_price"] = pd.to_numeric(d["unit_price"], errors="coerce").fillna(0).astype("float32")
    d["discount_amount"] = pd.to_numeric(d.get("discount_amount", 0), errors="coerce").fillna(0).astype("float32")
    d["price"] = pd.to_numeric(d.get("price", d["unit_price"]), errors="coerce").fillna(d["unit_price"]).astype("float32")
    d["cogs"] = pd.to_numeric(d.get("cogs", d["unit_price"] * 0.7), errors="coerce").fillna(0).astype("float32")

    d["list_revenue"] = d["quantity"].astype("float64") * d["price"].astype("float64")
    d["gross_revenue"] = d["quantity"].astype("float64") * d["unit_price"].astype("float64")
    d["net_revenue"] = d["gross_revenue"] - d["discount_amount"].astype("float64")
    d["total_cogs"] = d["quantity"].astype("float64") * d["cogs"].astype("float64")
    d["gross_profit"] = d["net_revenue"] - d["total_cogs"]

    d["year"] = d["order_date"].dt.year.astype("int16")
    d["quarter"] = ("Q" + d["order_date"].dt.quarter.astype(str)).astype("category")
    d["month"] = d["order_date"].dt.month.astype("int8")
    d["week"] = d["order_date"].dt.isocalendar().week.astype("int8")
    d["year_month"] = d["order_date"].dt.strftime("%Y-%m")
    d["year_quarter"] = d["year"].astype(str) + "-" + d["quarter"].astype(str)
    d["year_week"] = d["year"].astype(str) + "-W" + d["week"].astype(str).str.zfill(2)

    has_p = d.get("promo_id").notna() & (d.get("promo_id").astype(str) != "") if "promo_id" in d.columns else pd.Series(False, index=d.index)
    d["has_promo"] = np.where(has_p, "Có khuyến mãi", "Không khuyến mãi")
    for col, default_val in [
        ("region", "Unknown"), ("city", "Unknown"), ("segment", "Everyday"),
        ("category", "Streetwear"), ("acquisition_channel", "direct"),
        ("device_type", "desktop"), ("payment_method", "credit_card")
    ]:
        if col not in d.columns:
            d[col] = default_val
        else:
            d[col] = d[col].fillna(default_val).astype(str)

    conds = [
        d["category"].isin(["GenZ"]),
        d["category"].isin(["Casual", "Outdoor"]),
        d["region"] == "East",
        d["region"] == "Central",
        d["region"] == "West",
    ]
    choices = [
        "4. CV Danh mục Streetwear & GenZ",
        "5. CV Danh mục Casual & Outdoor",
        "1. CV Vận hành Đơn - Vùng East",
        "2. CV Vận hành Đơn - Vùng Central",
        "3. CV Vận hành Đơn - Vùng West",
    ]
    d["business_role"] = np.select(conds, choices, default="1. CV Vận hành Đơn - Vùng East")

    cat_list = [
        "order_status", "region", "city", "segment", "category",
        "acquisition_channel", "has_promo", "business_role",
        "device_type", "payment_method"
    ]
    if os.path.exists("products.csv") and ("product_name" not in d.columns or d["product_name"].isna().all()):
        try:
            prods_ref = pd.read_csv("products.csv", usecols=["product_id", "product_name", "category", "segment", "price", "cogs"]).drop_duplicates("product_id")
            drop_cols = [c for c in ["product_name", "category", "segment", "price", "cogs"] if c in d.columns]
            d = d.drop(columns=drop_cols).merge(prods_ref, on="product_id", how="left")
            d["product_name"] = d["product_name"].fillna(d["product_id"].astype(str))
            d["category"] = d["category"].fillna("Streetwear")
            d["segment"] = d["segment"].fillna("Everyday")
            d["price"] = pd.to_numeric(d["price"], errors="coerce").fillna(d["unit_price"])
            d["cogs"] = pd.to_numeric(d["cogs"], errors="coerce").fillna(d["unit_price"] * 0.7)
            d["list_revenue"] = d["quantity"].astype("float64") * d["price"].astype("float64")
            d["total_cogs"] = d["quantity"].astype("float64") * d["cogs"].astype("float64")
            d["gross_profit"] = d["net_revenue"] - d["total_cogs"]
        except Exception:
            pass

    if "product_name" not in d.columns:
        d["product_name"] = d["product_id"].astype(str)

    if os.path.exists("customers.csv") and "customer_id" in d.columns and (d["acquisition_channel"].astype(str) == "direct").all():
        try:
            cust_ref = pd.read_csv("customers.csv", usecols=["customer_id", "acquisition_channel"]).drop_duplicates("customer_id")
            d = d.drop(columns=["acquisition_channel"]).merge(cust_ref, on="customer_id", how="left")
            d["acquisition_channel"] = d["acquisition_channel"].fillna("direct")
        except Exception:
            pass

    if os.path.exists("geography.csv") and "zip" in d.columns and (d["region"].astype(str) == "Unknown").all():
        try:
            geo_ref = pd.read_csv("geography.csv", usecols=["zip", "city", "region"]).drop_duplicates("zip")
            d = d.drop(columns=["city", "region"]).merge(geo_ref, on="zip", how="left")
            d["city"] = d["city"].fillna("Unknown")
            d["region"] = d["region"].fillna("East")
        except Exception:
            pass

    for c in cat_list:
        if c in d.columns:
            d[c] = d[c].astype("category")
    return d

@st.cache_resource
def load_base_datasets():
    if os.path.exists("dashboard_cache.pkl"):
        df_raw = pd.read_pickle("dashboard_cache.pkl")
        conds = [
            df_raw["category"].astype(str).isin(["GenZ"]),
            df_raw["category"].astype(str).isin(["Casual", "Outdoor"]),
            df_raw["region"].astype(str) == "East",
            df_raw["region"].astype(str) == "Central",
            df_raw["region"].astype(str) == "West",
        ]
        choices = [
            "4. CV Danh mục Streetwear & GenZ",
            "5. CV Danh mục Casual & Outdoor",
            "1. CV Vận hành Đơn - Vùng East",
            "2. CV Vận hành Đơn - Vùng Central",
            "3. CV Vận hành Đơn - Vùng West",
        ]
        role_arr = np.select(conds, choices, default="1. CV Vận hành Đơn - Vùng East")
        df_raw["business_role"] = pd.Series(role_arr, index=df_raw.index).astype("category")
    else:
        orders = pd.read_csv(
            "orders.csv",
            usecols=["order_id", "order_date", "customer_id", "zip", "order_status", "payment_method", "device_type"]
        )
        orders["order_date"] = pd.to_datetime(orders["order_date"])
        orders = orders[(orders["order_date"] >= "2017-01-01") & (orders["order_date"] <= "2026-12-23")].copy()

        items = pd.read_csv(
            "order_items.csv",
            usecols=["order_id", "product_id", "quantity", "unit_price", "discount_amount", "promo_id"]
        )
        products = pd.read_csv(
            "products.csv",
            usecols=["product_id", "product_name", "category", "segment", "price", "cogs"]
        )
        customers = pd.read_csv("customers.csv", usecols=["customer_id", "acquisition_channel"])
        geo = pd.read_csv("geography.csv", usecols=["zip", "city", "region"]).drop_duplicates(subset=["zip"])

        df_raw = items.merge(orders, on="order_id", how="inner")
        df_raw = df_raw.merge(products, on="product_id", how="left")
        df_raw = df_raw.merge(customers, on="customer_id", how="left")
        df_raw = df_raw.merge(geo, on="zip", how="left")
        df_raw = enrich_sales_features(df_raw)

    df_clean = df_raw[~df_raw["order_status"].isin(["cancelled", "returned"])].copy()
    if os.path.exists("returns.csv"):
        returns_df = pd.read_csv("returns.csv", usecols=["return_id", "order_id", "return_reason", "refund_amount"])
    else:
        returns_df = pd.DataFrame()
    tasks_df = pd.read_csv("phan_viec_50_clean.csv") if os.path.exists("phan_viec_50_clean.csv") else pd.DataFrame()
    return df_raw, df_clean, returns_df, tasks_df

# ==============================================================================
# 6. MÀN HÌNH ĐĂNG NHẬP & ĐĂNG KÝ TÀI KHOẢN
# ==============================================================================
def render_login_screen():
    st.markdown("""
    <div class="top-banner" style="text-align:center;">
        <h2>🔐 HỆ THỐNG PHÂN TÍCH BÁN HÀNG & ĐIỀU HÀNH DOANH NGHIỆP SAIGONFLEX (2017–2026)</h2>
        <p>Cổng xác thực phân quyền 4 cấp (Sysadmin • Director • Leader • Staff), Tách biệt Nhiệm vụ (SoD) & Nhật ký kiểm toán</p>
    </div>
    """, unsafe_allow_html=True)

    _, col_center, _ = st.columns([1.1, 1.4, 1.1])
    with col_center:
        tab_login, tab_register = st.tabs(["🔑 Đăng nhập Hệ thống", "📝 Đăng ký Tài khoản mới"])

        with tab_login:
            with st.form("login_form"):
                username_in = st.text_input("Tên đăng nhập hoặc Mã NV (VD: usr-001, usr-004, usr-008, usr-018, usr-051)", value="usr-001")
                password_in = st.text_input("Mật khẩu (Mặc định demo: 123456)", type="password", value="123456")
                submitted = st.form_submit_button("Đăng nhập vào Dashboard", use_container_width=True, type="primary")

                if submitted:
                    users_df = st.session_state.users_db
                    u_clean = username_in.strip().lower()
                    matched = users_df[
                        (users_df["username"].str.lower() == u_clean) |
                        (users_df["user_id"].str.lower() == u_clean) |
                        (users_df["email"].str.lower() == u_clean)
                    ]
                    if matched.empty:
                        log_login_event(username_in, "Không xác định", "Unknown", "Thất bại (Sai tài khoản)")
                        st.error("❌ Tài khoản không tồn tại. Vui lòng nhập Mã NV (VD: usr-001) hoặc Email đã đăng ký.")
                    else:
                        user_row = matched.iloc[0]
                        if user_row["password_hash"] != hash_password(password_in):
                            log_login_event(user_row["user_id"], user_row["full_name"], user_row["role"], "Thất bại (Sai mật khẩu)")
                            st.error("❌ Mật khẩu không chính xác.")
                        elif user_row["approval_status"] != "Approved":
                            log_login_event(user_row["user_id"], user_row["full_name"], user_row["role"], f"Bị từ chối ({user_row['approval_status']})")
                            st.warning(f"⏳ Tài khoản **{user_row['full_name']} ({user_row['user_id']})** đang ở trạng thái **{user_row['approval_status']}**. Vui lòng đăng nhập `usr-001` để kiểm tra tại Tab 7.")
                        else:
                            log_login_event(user_row["user_id"], user_row["full_name"], user_row["role"], "Thành công (Approved)")
                            st.session_state.authenticated = True
                            st.session_state.current_user = user_row.to_dict()
                            st.rerun()

            st.info(
                "**Tài khoản mẫu (Mật khẩu: `123456`):**\n"
                "- `usr-001` (Sysadmin - Quản trị hệ thống, tài khoản, Audit & Backup)\n"
                "- `usr-004` (Director - Điều hành toàn hệ thống & phê duyệt hạn mức cao)\n"
                "- `usr-008` (Leader - Vùng East) | `usr-018` (Staff - Vùng East)\n"
                "- `usr-051` (Staff - **Đang Chờ duyệt / Pending**)"
            )

        with tab_register:
            with st.form("register_form"):
                reg_name = st.text_input("Họ và tên nhân sự *")
                reg_user = st.text_input("Tên đăng nhập (viết liền không dấu, VD: lenhi) *")
                reg_email = st.text_input("Email doanh nghiệp *")
                reg_role = st.selectbox("Vai trò đề xuất", ["Staff", "Leader", "Director"])
                reg_region = st.selectbox("Vùng phụ trách", ["East", "Central", "West", "All"])
                reg_pw = st.text_input("Mật khẩu *", type="password")
                if st.form_submit_button("Gửi yêu cầu tạo tài khoản (Chờ duyệt)", use_container_width=True):
                    if not reg_name or not reg_user or not reg_pw:
                        st.error("Vui lòng nhập đầy đủ Họ tên, Tên đăng nhập và Mật khẩu.")
                    elif reg_user.lower() in st.session_state.users_db["username"].str.lower().values:
                        st.error("Tên đăng nhập đã tồn tại!")
                    else:
                        new_uid = f"USR-{len(st.session_state.users_db) + 1:03d}"
                        new_user_row = pd.DataFrame([{
                            "user_id": new_uid, "username": reg_user.strip().lower(), "full_name": reg_name.strip(),
                            "email": reg_email.strip(), "role": reg_role, "department": "Kinh doanh & Vận hành",
                            "manager_id": "USR-004", "assigned_region": reg_region, "managed_tables": "orders, order_items",
                            "status": "Pending", "hire_date": datetime.now().strftime("%Y-%m-%d"),
                            "last_access_review": "Chưa rà soát",
                            "password_hash": hash_password(reg_pw), "approval_status": "Pending",
                        }])
                        st.session_state.users_db = pd.concat([st.session_state.users_db, new_user_row], ignore_index=True)
                        save_users_db()
                        log_login_event(new_uid, reg_name, reg_role, "Đăng ký mới (Trạng thái: Chờ duyệt)")
                        st.success(f"✅ Đã tạo tài khoản **{new_uid}** (Tên đăng nhập: `{reg_user.strip().lower()}`) ở trạng thái **Chờ duyệt (Pending)**.")

# ==============================================================================
# 7. HÀM HỖ TRỢ & GIAO DIỆN CHÍNH DASHBOARD
# ==============================================================================
def fmt_vnd(val, masked: bool = False):
    if masked:
        return "🔒 Bị giới hạn"
    if abs(val) >= 1e9:
        return f"{val/1e9:,.2f} Tỷ"
    elif abs(val) >= 1e6:
        return f"{val/1e6:,.2f} Tr"
    return f"{val:,.0f}"

def reset_all_filters():
    filter_keys = [
        "f_years", "f_quarters", "f_months", "f_weeks", "f_segments",
        "f_regions", "f_cities", "f_channels", "f_roles", "f_statuses",
        "f_promos", "f_date_range"
    ]
    for k in filter_keys:
        if k in st.session_state:
            del st.session_state[k]
    st.session_state.data_mode = "clean"

def render_dashboard():
    user = st.session_state.current_user
    perms = get_user_perms(user["role"])
    df_raw_base, df_clean_base, returns_df, tasks_df = load_base_datasets()

    new_df = st.session_state.uploaded_new_data
    if not new_df.empty:
        df_raw_all = pd.concat([df_raw_base, new_df], ignore_index=True)
        df_clean_all = pd.concat([df_clean_base, new_df[~new_df["order_status"].isin(["cancelled", "returned"])]], ignore_index=True)
    else:
        df_raw_all = df_raw_base
        df_clean_all = df_clean_base

    user_region = user.get("assigned_region", "All")
    if perms["scope"] in ["Region", "Owner"] and user_region not in ["All", "NONE", ""]:
        df_raw_scoped = df_raw_all[df_raw_all["region"] == user_region]
        df_clean_scoped = df_clean_all[df_clean_all["region"] == user_region]
    else:
        df_raw_scoped = df_raw_all
        df_clean_scoped = df_clean_all

    if perms["scope"] in ["Region", "Owner"] and user_region not in ["All", "NONE", ""]:
        df_init_clean_scoped = df_clean_base[df_clean_base["region"] == user_region]
        df_new_scoped = new_df[new_df["region"] == user_region] if not new_df.empty else new_df
    else:
        df_init_clean_scoped = df_clean_base
        df_new_scoped = new_df

    df_hist_scoped = df_clean_scoped[df_clean_scoped["year"].between(2017, 2021)]
    df_curr_scoped = df_clean_scoped[df_clean_scoped["year"].between(2022, 2026)]

    DATA_MODE_MAP = {
        "raw": ("Dữ liệu thô", df_raw_scoped),
        "clean": ("Dữ liệu sạch", df_clean_scoped),
        "initial": ("Dữ liệu xử lý ban đầu", df_init_clean_scoped),
        "history": ("Dữ liệu lịch sử (2017–2021)", df_hist_scoped),
        "current": ("Dữ liệu hiện tại (2022–2026)", df_curr_scoped),
        "incremental": ("Dữ liệu phát sinh (Upload mới)", df_new_scoped if not df_new_scoped.empty else df_clean_scoped.iloc[0:0]),
    }
    if st.session_state.data_mode not in DATA_MODE_MAP:
        st.session_state.data_mode = "clean"
    active_mode_label, active_df = DATA_MODE_MAP[st.session_state.data_mode]

    # SIDEBAR BỘ LỌC ĐA CHIỀU
    with st.sidebar:
        st.markdown(f"### 👤 {user['full_name']}")
        st.caption(f"Mã: **{user['user_id']}** | Vai trò: **{user['role']}** | Vùng: **{user_region}**")
        st.caption(f"Nhãn bảo mật: `{perms['watermark_label']}` | Giới hạn xuất: `{perms['export_row_limit']:,} dòng`")
        if st.button("🚪 Đăng xuất", use_container_width=True):
            handle_logout()

        st.divider()
        st.markdown("### 🎛️ BỘ LỌC ĐA CHIỀU")
        st.caption("Không chọn ô nào = Lấy toàn bộ dữ liệu trong phạm vi quyền")

        if not active_df.empty:
            min_d = active_df["order_date"].min().date()
            max_d = active_df["order_date"].max().date()
        else:
            min_d = df_clean_scoped["order_date"].min().date()
            max_d = df_clean_scoped["order_date"].max().date()
        date_range = st.date_input("📅 Khoảng ngày", value=(min_d, max_d), min_value=min_d, max_value=max_d, key="f_date_range")

        sel_years = st.multiselect("Năm (2017–2026)", sorted(active_df["year"].unique().tolist()), key="f_years")
        sel_quarters = st.multiselect("Quý (Q1–Q4)", ["Q1", "Q2", "Q3", "Q4"], key="f_quarters")
        sel_months = st.multiselect("Tháng (T1–T12)", list(range(1, 13)), format_func=lambda x: f"Tháng {x}", key="f_months")
        sel_weeks = st.multiselect("Tuần (W1–W53)", list(range(1, 54)), key="f_weeks")

        st.markdown("---")
        sel_segments = st.multiselect("Danh mục Sản phẩm", sorted(active_df["category"].astype(str).unique().tolist()), key="f_segments")
        sel_regions = st.multiselect("Miền / Khu vực", sorted(active_df["region"].astype(str).unique().tolist()), key="f_regions")
        top_cities = active_df["city"].value_counts().head(50).index.tolist()
        sel_cities = st.multiselect("Tỉnh / Thành phố (Top 50)", sorted([str(c) for c in top_cities]), key="f_cities")
        sel_channels = st.multiselect("Kênh bán hàng", sorted(active_df["acquisition_channel"].astype(str).unique().tolist()), key="f_channels")
        sel_roles = st.multiselect("Chức vụ kinh doanh", sorted(active_df["business_role"].astype(str).unique().tolist()), key="f_roles")
        sel_statuses = st.multiselect("Trạng thái đơn hàng", sorted(df_raw_scoped["order_status"].astype(str).unique().tolist()), key="f_statuses")
        sel_promos = st.multiselect("Khuyến mãi", ["Có khuyến mãi", "Không khuyến mãi"], key="f_promos")

    mask = pd.Series(True, index=active_df.index)
    if isinstance(date_range, tuple) and len(date_range) == 2:
        mask &= (active_df["order_date"].dt.date >= date_range[0]) & (active_df["order_date"].dt.date <= date_range[1])
    if sel_years:
        mask &= active_df["year"].isin(sel_years)
    if sel_quarters:
        mask &= active_df["quarter"].isin(sel_quarters)
    if sel_months:
        mask &= active_df["month"].isin(sel_months)
    if sel_weeks:
        mask &= active_df["week"].isin(sel_weeks)
    if sel_segments:
        mask &= active_df["category"].isin(sel_segments)
    if sel_regions:
        mask &= active_df["region"].isin(sel_regions)
    if sel_cities:
        mask &= active_df["city"].isin(sel_cities)
    if sel_channels:
        mask &= active_df["acquisition_channel"].isin(sel_channels)
    if sel_roles:
        mask &= active_df["business_role"].isin(sel_roles)
    if sel_statuses:
        mask &= active_df["order_status"].isin(sel_statuses)
    if sel_promos:
        mask &= active_df["has_promo"].isin(sel_promos)

    df_filtered = active_df[mask]

    filter_summary_str = (
        f"Nguồn: {active_mode_label} | Phạm vi quyền: {perms['scope']} | "
        f"Năm: {sel_years if sel_years else 'Tất cả'} | Quý: {sel_quarters if sel_quarters else 'Tất cả'} | "
        f"Tháng: {sel_months if sel_months else 'Tất cả'} | Tuần: {sel_weeks if sel_weeks else 'Tất cả'}"
    )

    st.markdown("""
    <div class="top-banner">
        <h2>📊 SAIGONFLEX EXECUTIVE SALES & OPERATIONS INTELLIGENCE (2017 – 2026)</h2>
        <p>Hệ thống giám sát Doanh thu • Lợi nhuận gộp • Dự báo Tăng trưởng • Cảnh báo Rủi ro & Quản trị Phân quyền RBAC/SoD</p>
    </div>
    """, unsafe_allow_html=True)

    mode_options = list(DATA_MODE_MAP.keys())
    sb_col1, sb_col2, sb_col3 = st.columns([2.1, 1.3, 0.6])
    with sb_col1:
        yr_lbl = ", ".join(map(str, sel_years)) if sel_years else "Tất cả"
        qt_lbl = ", ".join(sel_quarters) if sel_quarters else "Tất cả"
        mo_lbl = ", ".join(map(str, sel_months)) if sel_months else "Tất cả"
        status_html = (
            f'<div class="status-bar"><span class="badge-teal">● ĐANG HIỂN THỊ</span>'
            f'<b>Nguồn:</b> {active_mode_label} &nbsp;|&nbsp; <b>Phạm vi:</b> {perms["scope"]} &nbsp;|&nbsp; '
            f'<b>Đang lọc:</b> {len(df_filtered):,} dòng &nbsp;|&nbsp; '
            f'<b>Năm:</b> {yr_lbl} &nbsp;|&nbsp; <b>Quý:</b> {qt_lbl} &nbsp;|&nbsp; <b>Tháng:</b> {mo_lbl}</div>'
        )
        st.markdown(status_html, unsafe_allow_html=True)

    with sb_col2:
        chosen_mode = st.selectbox(
            "Chọn tầng dữ liệu hiển thị:",
            options=mode_options,
            index=mode_options.index(st.session_state.data_mode),
            format_func=lambda k: f"📂 {DATA_MODE_MAP[k][0]}",
            label_visibility="collapsed",
            key="top_data_mode_selector"
        )
        if chosen_mode != st.session_state.data_mode:
            st.session_state.data_mode = chosen_mode
            st.rerun()

    with sb_col3:
        if st.button("🔄 Đặt lại lọc", use_container_width=True):
            reset_all_filters()
            st.rerun()

    cnt_raw = len(df_raw_scoped)
    cnt_clean = len(df_clean_scoped)
    cnt_initial = len(df_init_clean_scoped)
    cnt_hist_17_21 = len(df_hist_scoped)
    cnt_curr_22_26 = len(df_curr_scoped)
    cnt_new_uploaded = len(df_new_scoped)

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    count_cards = [
        (c1, "1. Dữ liệu thô", f"{cnt_raw:,}", "100% giao dịch gốc + mới"),
        (c2, "2. Dữ liệu sạch", f"{cnt_clean:,}", f"{(cnt_clean/cnt_raw*100 if cnt_raw else 0):.1f}% hợp lệ toàn kho"),
        (c3, "3. DL xử lý ban đầu", f"{cnt_initial:,}", "Dữ liệu sạch nền tảng"),
        (c4, "4. Dữ liệu lịch sử", f"{cnt_hist_17_21:,}", "Giai đoạn 2017–2021"),
        (c5, "5. Dữ liệu hiện tại", f"{cnt_curr_22_26:,}", "Giai đoạn 2022–2026"),
        (c6, "6. Dữ liệu phát sinh", f"{cnt_new_uploaded:,}", "Dữ liệu mới Upload ETL"),
    ]
    for col_obj, lbl, val_str, sub_str in count_cards:
        with col_obj:
            card_html = f'<div class="count-card"><div class="label">{lbl}</div><div class="val">{val_str}</div><div class="sub">{sub_str}</div></div>'
            st.markdown(card_html, unsafe_allow_html=True)

    st.markdown("<div style='height: 8px;'></div>", unsafe_allow_html=True)

    with st.expander("🤖 Trợ lý Hỏi – Đáp Dữ liệu Thông minh (AI Data Copilot — Hỏi nhanh KPI bằng tiếng Việt)", expanded=False):
        cp_c1, cp_c2 = st.columns([3, 1.2])
        with cp_c1:
            user_q = st.text_input(
                "Nhập câu hỏi phân tích trên tập dữ liệu đang lọc:",
                key="copilot_query",
                placeholder="Ví dụ: Top 5 sản phẩm bán lỗ sâu nhất là gì?"
            )
        with cp_c2:
            quick_q = st.selectbox(
                "Hoặc chọn câu hỏi mẫu:",
                [
                    "-- Chọn câu hỏi gợi ý --",
                    "Tổng quan doanh thu & lợi nhuận hiện tại?",
                    "Top 5 sản phẩm bán lỗ sâu nhất?",
                    "Doanh thu và biên lợi nhuận theo từng miền?",
                    "Kênh bán hàng nào đem lại doanh thu cao nhất?",
                    "So sánh đơn có khuyến mãi và không khuyến mãi?"
                ],
                key="copilot_preset"
            )

        active_q = user_q.strip() if user_q.strip() else (quick_q if quick_q != "-- Chọn câu hỏi gợi ý --" else "")
        if active_q and not df_filtered.empty:
            if not perms["can_view_revenue"]:
                st.warning("🔒 Vai trò **Sysadmin** được tách biệt khỏi số liệu doanh thu/lợi nhuận nghiệp vụ theo nguyên tắc SoD.")
            else:
                ql = active_q.lower()
                if ("lỗ" in ql or "sku" in ql or "sản phẩm" in ql) and perms["can_view_cogs"]:
                    top_bad_sku = df_filtered.groupby(["product_id", "product_name", "category"], as_index=False, observed=True).agg(
                        qty=("quantity", "sum"), net_revenue=("net_revenue", "sum"), gross_profit=("gross_profit", "sum")
                    ).sort_values("gross_profit").head(5)
                    st.success(f"💡 **Kết quả phân tích cho:** *{active_q}* — Top 5 mã SKU có lợi nhuận gộp thấp nhất:")
                    st.dataframe(top_bad_sku, use_container_width=True, hide_index=True)
                elif ("lỗ" in ql or "sku" in ql or "sản phẩm" in ql) and not perms["can_view_cogs"]:
                    st.info("🔒 Bạn không có quyền xem giá vốn & lợi nhuận âm/lỗ chi tiết của SKU (`can_view_cogs = False`).")
                elif "miền" in ql or "khu vực" in ql or "region" in ql:
                    reg_ans = df_filtered.groupby("region", as_index=False, observed=True).agg(
                        orders=("order_id", "nunique"), net_revenue=("net_revenue", "sum")
                    ).sort_values("net_revenue", ascending=False)
                    st.success(f"💡 **Miền dẫn đầu là {reg_ans.iloc[0]['region']}** với doanh thu thuần **{fmt_vnd(reg_ans.iloc[0]['net_revenue'])}**.")
                    st.dataframe(reg_ans, use_container_width=True, hide_index=True)
                elif "kênh" in ql or "channel" in ql:
                    ch_ans = df_filtered.groupby("acquisition_channel", as_index=False, observed=True).agg(
                        orders=("order_id", "nunique"), net_revenue=("net_revenue", "sum")
                    ).sort_values("net_revenue", ascending=False)
                    st.success(f"💡 **Kênh hiệu quả nhất là `{ch_ans.iloc[0]['acquisition_channel']}`** đạt **{fmt_vnd(ch_ans.iloc[0]['net_revenue'])}**.")
                    st.dataframe(ch_ans, use_container_width=True, hide_index=True)
                elif "khuyến mãi" in ql or "promo" in ql or "giảm giá" in ql:
                    pr_ans = df_filtered.groupby("has_promo", as_index=False, observed=True).agg(
                        orders=("order_id", "nunique"), discount=("discount_amount", "sum"), net_revenue=("net_revenue", "sum")
                    )
                    st.success("💡 **Đối chiếu hiệu quả Khuyến mãi:**")
                    st.dataframe(pr_ans, use_container_width=True, hide_index=True)
                else:
                    tot_r = df_filtered["net_revenue"].sum()
                    tot_p = df_filtered["gross_profit"].sum()
                    mg = (tot_p / tot_r * 100) if tot_r > 0 else 0
                    st.success(
                        f"💡 **Tóm tắt nhanh phạm vi hiện tại:** **{df_filtered['order_id'].nunique():,} đơn hàng**, "
                        f"Doanh thu thuần **{fmt_vnd(tot_r)}**, "
                        f"Lợi nhuận gộp **{fmt_vnd(tot_p, masked=not perms['can_view_cogs'])}**"
                        + (f" (Biên LN: **{mg:.2f}**%)." if perms["can_view_cogs"] else ".")
                    )

    tabs = st.tabs([
        "1️⃣ Tổng quan",
        "2️⃣ Sản phẩm & Thời gian",
        "3️⃣ Khuyến mãi & Hoàn trả",
        "4️⃣ Khách hàng & Khu vực",
        "5️⃣ Traffic & Đối soát",
        "6️⃣ Dự báo, What-if & Rủi ro",
        "7️⃣ Quản trị Dữ liệu, Phân việc & User"
    ])

    # ==========================================================================
    # TAB 1: TỔNG QUAN
    # ==========================================================================
    with tabs[0]:
        if df_filtered.empty:
            st.warning("Không có dữ liệu khớp với bộ lọc hiện tại.")
        elif not perms["can_view_revenue"]:
            st.info(
                "🛡️ **Chế độ Tách biệt Nhiệm vụ (Segregation of Duties - SoD):** "
                "Tài khoản **Sysadmin** chỉ quản trị hạ tầng, tài khoản, sao lưu và Audit Log; không hiển thị báo cáo doanh thu/lợi nhuận kinh doanh."
            )
        else:
            net_rev = df_filtered["net_revenue"].sum()
            gross_profit = df_filtered["gross_profit"].sum()
            margin_pct = (gross_profit / net_rev * 100) if net_rev > 0 else 0.0
            valid_orders = df_filtered["order_id"].nunique()
            aov = (net_rev / valid_orders) if valid_orders > 0 else 0.0

            yearly_rev = df_filtered.groupby("year")["net_revenue"].sum().sort_index()
            if len(yearly_rev) >= 2:
                yoy_pct = ((yearly_rev.iloc[-1] - yearly_rev.iloc[-2]) / yearly_rev.iloc[-2]) * 100
                yoy_label = f"Năm {yearly_rev.index[-1]} vs {yearly_rev.index[-2]}"
            else:
                yoy_pct, yoy_label = 0.0, "Cần >= 2 năm"

            can_cogs = perms["can_view_cogs"]

            st.subheader("🎯 Nhóm 1: Chỉ số cốt lõi (Executive Overview)")
            k1, k2, k3, k4, k5, k6 = st.columns(6)
            k1.markdown(f'<div class="kpi-card"><div class="kpi-title">Doanh thu thuần</div><div class="kpi-value">{fmt_vnd(net_rev)}</div><div class="kpi-delta-pos">Sau giảm giá & hủy/hoàn</div></div>', unsafe_allow_html=True)
            k2.markdown(f'<div class="kpi-card"><div class="kpi-title">Lợi nhuận gộp</div><div class="kpi-value">{fmt_vnd(gross_profit, masked=not can_cogs)}</div><div class="kpi-delta-pos">{"Net Rev - COGS" if can_cogs else "Ẩn với Staff"}</div></div>', unsafe_allow_html=True)
            m_str = f"{margin_pct:.2f}%" if can_cogs else "🔒 Ẩn"
            m_cls = "kpi-delta-pos" if (not can_cogs or margin_pct >= 8) else "kpi-delta-neg"
            k3.markdown(f'<div class="kpi-card"><div class="kpi-title">Biên lợi nhuận %</div><div class="kpi-value">{m_str}</div><div class="{m_cls}">Mục tiêu: >= 8.0%</div></div>', unsafe_allow_html=True)
            k4.markdown(f'<div class="kpi-card"><div class="kpi-title">Số đơn hợp lệ</div><div class="kpi-value">{valid_orders:,}</div><div class="kpi-delta-pos">{len(df_filtered):,} dòng SP</div></div>', unsafe_allow_html=True)
            k5.markdown(f'<div class="kpi-card"><div class="kpi-title">AOV (TB/đơn)</div><div class="kpi-value">{aov:,.0f}</div><div class="kpi-delta-pos">VNĐ / đơn hàng</div></div>', unsafe_allow_html=True)
            y_cls = "kpi-delta-pos" if yoy_pct >= 0 else "kpi-delta-neg"
            k6.markdown(f'<div class="kpi-card"><div class="kpi-title">Tăng trưởng YoY %</div><div class="kpi-value">{yoy_pct:+.2f}%</div><div class="{y_cls}">{yoy_label}</div></div>', unsafe_allow_html=True)

            gross_rev = df_filtered["gross_revenue"].sum()
            list_rev = df_filtered["list_revenue"].sum()
            cogs_val = df_filtered["total_cogs"].sum()
            num_days = max((df_filtered["order_date"].max() - df_filtered["order_date"].min()).days + 1, 1)
            rev_per_day = net_rev / num_days

            prod_grp = df_filtered.groupby("product_id")["gross_profit"].sum()
            loss_prod_cnt = int((prod_grp < 0).sum())
            tot_prod_cnt = max(len(prod_grp), 1)
            month_grp = df_filtered.groupby("year_month")["gross_profit"].sum()
            loss_month_cnt = int((month_grp < 0).sum())

            st.subheader("💹 Nhóm 2: Chi tiết doanh số & Hiệu quả sinh lời")
            s1, s2, s3, s4, s5, s6 = st.columns(6)
            s1.markdown(f'<div class="kpi-card secondary"><div class="kpi-title">Doanh thu gộp</div><div class="kpi-value">{fmt_vnd(gross_rev)}</div><div class="kpi-delta-pos">Trước chiết khấu</div></div>', unsafe_allow_html=True)
            s2.markdown(f'<div class="kpi-card secondary"><div class="kpi-title">Doanh thu niêm yết</div><div class="kpi-value">{fmt_vnd(list_rev)}</div><div class="kpi-delta-pos">Giá gốc Catalog</div></div>', unsafe_allow_html=True)
            s3.markdown(f'<div class="kpi-card secondary"><div class="kpi-title">Giá vốn (COGS)</div><div class="kpi-value">{fmt_vnd(cogs_val, masked=not can_cogs)}</div><div class="kpi-delta-neg">{"Dữ liệu nhạy cảm" if not can_cogs else f"{(cogs_val/net_rev*100 if net_rev else 0):.1f}% DT thuần"}</div></div>', unsafe_allow_html=True)
            s4.markdown(f'<div class="kpi-card secondary"><div class="kpi-title">Doanh thu TB / ngày</div><div class="kpi-value">{fmt_vnd(rev_per_day)}</div><div class="kpi-delta-pos">Trên {num_days:,} ngày</div></div>', unsafe_allow_html=True)
            s5_val = "🔒 Ẩn" if not can_cogs else f"{loss_prod_cnt} / {tot_prod_cnt}"
            s5_sub = "Chỉ Leader/Director" if not can_cogs else f"Chiếm {loss_prod_cnt/tot_prod_cnt*100:.1f}% SP"
            s5.markdown(f'<div class="kpi-card secondary"><div class="kpi-title">Số SP bán lỗ</div><div class="kpi-value">{s5_val}</div><div class="kpi-delta-neg">{s5_sub}</div></div>', unsafe_allow_html=True)
            s6_val = "🔒 Ẩn" if not can_cogs else f"{loss_month_cnt} / {len(month_grp)}"
            s6_sub = "Chỉ Leader/Director" if not can_cogs else "Lợi nhuận gộp < 0"
            s6.markdown(f'<div class="kpi-card secondary"><div class="kpi-title">Số tháng/kỳ lỗ</div><div class="kpi-value">{s6_val}</div><div class="kpi-delta-neg">{s6_sub}</div></div>', unsafe_allow_html=True)

            st.subheader("📈 Biểu đồ kết hợp: Doanh thu thuần & Lợi nhuận gộp theo chu kỳ (2017–2026)")
            granularity = st.radio("Chọn kỳ phân tích:", ["Tháng (Year-Month)", "Quý (Year-Quarter)", "Năm (Year)", "Tuần (Year-Week)"], horizontal=True)
            t_col = {"Tháng (Year-Month)": "year_month", "Quý (Year-Quarter)": "year_quarter", "Năm (Year)": "year", "Tuần (Year-Week)": "year_week"}[granularity]
            ts_df = df_filtered.groupby(t_col, as_index=False, observed=True).agg(net_revenue=("net_revenue", "sum"), gross_profit=("gross_profit", "sum")).sort_values(t_col)

            rev_mean = ts_df["net_revenue"].mean()
            rev_std = ts_df["net_revenue"].std()
            ts_df["z_score"] = ((ts_df["net_revenue"] - rev_mean) / rev_std) if (pd.notna(rev_std) and rev_std > 0) else 0.0
            anomalies = ts_df[ts_df["z_score"].abs() >= 1.8].copy()

            fig_combo = make_subplots(specs=[[{"secondary_y": can_cogs}]])
            fig_combo.add_trace(go.Bar(x=ts_df[t_col].astype(str), y=ts_df["net_revenue"], name="Doanh thu thuần", marker_color="#0D9488", opacity=0.85), secondary_y=False)
            if can_cogs:
                fig_combo.add_trace(go.Scatter(x=ts_df[t_col].astype(str), y=ts_df["gross_profit"], name="Lợi nhuận gộp", mode="lines+markers", line=dict(color="#F59E0B", width=2.5)), secondary_y=True)
            if not anomalies.empty:
                fig_combo.add_trace(
                    go.Scatter(
                        x=anomalies[t_col].astype(str),
                        y=anomalies["net_revenue"],
                        name="⚠️ Điểm bất thường (|Z| >= 1.8)",
                        mode="markers",
                        marker=dict(color="#DC2626", size=13, symbol="diamond", line=dict(width=2, color="white"))
                    ),
                    secondary_y=False
                )
            fig_combo.update_layout(height=400, template="plotly_white", hovermode="x unified", legend=dict(orientation="h", y=1.05, x=1, xanchor="right"))
            st.plotly_chart(fig_combo, use_container_width=True)

            if not anomalies.empty:
                anomalies["Loại biến động"] = np.where(anomalies["z_score"] > 0, "🚀 Tăng đột biến (Spike)", "📉 Sụt giảm bất thường (Drop)")
                st.warning(f"🚨 **Anomaly Detection:** Phát hiện **{len(anomalies)} kỳ** có biến động doanh thu bất thường (|Z-Score| >= 1.8):")
                st.dataframe(
                    anomalies[[t_col, "net_revenue", "z_score", "Loại biến động"]].rename(
                        columns={t_col: "Kỳ", "net_revenue": "Doanh thu thuần", "z_score": "Chỉ số Z-Score"}
                    ),
                    use_container_width=True,
                    hide_index=True
                )

            st.markdown("---")
            col_wf, col_pop = st.columns([1.25, 1])

            with col_wf:
                st.subheader("🌊 Biểu đồ Thác nước Lợi nhuận (Profit Waterfall)")
                if not can_cogs:
                    st.info("🔒 Biểu đồ thác nước COGS & Lợi nhuận gộp chỉ hiển thị cho vai trò Leader / Director.")
                else:
                    w_list_rev = df_filtered["list_revenue"].sum()
                    w_markdown = w_list_rev - df_filtered["gross_revenue"].sum()
                    w_promo_disc = df_filtered["discount_amount"].sum()
                    w_net_rev = df_filtered["net_revenue"].sum()
                    w_cogs = df_filtered["total_cogs"].sum()
                    w_gp = df_filtered["gross_profit"].sum()

                    fig_wf = go.Figure(go.Waterfall(
                        orientation="v",
                        measure=["absolute", "relative", "relative", "total", "relative", "total"],
                        x=["DT Niêm yết", "Giảm giá Catalog", "Chiết khấu KM", "DT Thuần", "Giá vốn (COGS)", "Lợi nhuận gộp"],
                        textposition="outside",
                        text=[fmt_vnd(v) for v in [w_list_rev, -w_markdown, -w_promo_disc, w_net_rev, -w_cogs, w_gp]],
                        y=[w_list_rev, -w_markdown, -w_promo_disc, w_net_rev, -w_cogs, w_gp],
                        connector={"line": {"color": "#94A3B8"}},
                        decreasing={"marker": {"color": "#F43F5E"}},
                        increasing={"marker": {"color": "#0D9488"}},
                        totals={"marker": {"color": "#0284C7"}}
                    ))
                    fig_wf.update_layout(height=390, template="plotly_white", showlegend=False)
                    st.plotly_chart(fig_wf, use_container_width=True)

            with col_pop:
                st.subheader("⚖️ So sánh Kỳ với Kỳ (Period-over-Period)")
                avail_periods = sorted(df_clean_scoped["year_quarter"].astype(str).unique().tolist())
                if len(avail_periods) >= 2:
                    p_c1, p_c2 = st.columns(2)
                    p_curr = p_c1.selectbox("Kỳ hiện tại (A)", avail_periods, index=len(avail_periods) - 1, key="pop_a")
                    p_prev = p_c2.selectbox("Kỳ đối chiếu (B)", avail_periods, index=len(avail_periods) - 2, key="pop_b")

                    df_a = df_clean_scoped[df_clean_scoped["year_quarter"].astype(str) == p_curr]
                    df_b = df_clean_scoped[df_clean_scoped["year_quarter"].astype(str) == p_prev]

                    metrics_to_cmp = [("Doanh thu thuần", df_a["net_revenue"].sum(), df_b["net_revenue"].sum())]
                    if can_cogs:
                        metrics_to_cmp.append(("Lợi nhuận gộp", df_a["gross_profit"].sum(), df_b["gross_profit"].sum()))
                    metrics_to_cmp.extend([
                        ("Số đơn hàng", df_a["order_id"].nunique(), df_b["order_id"].nunique()),
                        ("Sản lượng bán", df_a["quantity"].sum(), df_b["quantity"].sum()),
                    ])

                    pop_rows = []
                    for metric_name, val_a, val_b in metrics_to_cmp:
                        diff_pct = ((val_a - val_b) / val_b * 100) if val_b != 0 else 0.0
                        pop_rows.append({
                            "Chỉ tiêu": metric_name,
                            f"Kỳ {p_curr}": f"{val_a:,.0f}",
                            f"Kỳ {p_prev}": f"{val_b:,.0f}",
                            "Chênh lệch %": f"{diff_pct:+.2f}%"
                        })
                    st.dataframe(pd.DataFrame(pop_rows), use_container_width=True, hide_index=True)

    # ==========================================================================
    # TAB 2: SẢN PHẨM & THỜI GIAN
    # ==========================================================================
    with tabs[1]:
        if not perms["can_view_revenue"]:
            st.info("🔒 Vai trò **Sysadmin** không truy cập báo cáo sản phẩm & doanh thu nghiệp vụ.")
        else:
            st.subheader("👕 Chỉ số Hiệu suất Danh mục & Mùa vụ Sản phẩm")
            can_cogs = perms["can_view_cogs"]
            tot_skus = df_filtered["product_id"].nunique()
            tot_units = int(df_filtered["quantity"].sum())
            sku_summary = df_filtered.groupby(["product_id", "product_name", "category", "segment"], as_index=False, observed=True).agg(
                qty=("quantity", "sum"), net_revenue=("net_revenue", "sum"), cogs=("total_cogs", "sum"), gross_profit=("gross_profit", "sum")
            )
            sku_summary["margin_pct"] = np.where(sku_summary["net_revenue"] > 0, sku_summary["gross_profit"] / sku_summary["net_revenue"] * 100, 0)
            best_sku = sku_summary.sort_values("net_revenue", ascending=False).iloc[0]["product_name"] if not sku_summary.empty else "-"
            loss_sku_cnt = int((sku_summary["gross_profit"] < 0).sum()) if not sku_summary.empty else 0
            loss_sku_rate = (sku_summary["gross_profit"] < 0).mean() * 100 if not sku_summary.empty else 0
            avg_profit_per_sku = sku_summary["gross_profit"].mean() if not sku_summary.empty else 0
            peak_month = int(df_filtered.groupby("month")["net_revenue"].sum().idxmax()) if not df_filtered.empty else 0

            pk1, pk2, pk3, pk4, pk5, pk6 = st.columns(6)
            pk1.markdown(f'<div class="kpi-card"><div class="kpi-title">Số mã SKU phát sinh</div><div class="kpi-value">{tot_skus:,}</div><div class="kpi-delta-pos">Trong phạm vi quyền</div></div>', unsafe_allow_html=True)
            pk2.markdown(f'<div class="kpi-card"><div class="kpi-title">Tổng sản lượng bán</div><div class="kpi-value">{tot_units:,}</div><div class="kpi-delta-pos">Đơn vị sản phẩm (SP)</div></div>', unsafe_allow_html=True)
            pk3.markdown(f'<div class="kpi-card"><div class="kpi-title">SKU Doanh thu Top 1</div><div class="kpi-value" style="font-size:1.05rem;">{best_sku}</div><div class="kpi-delta-pos">Dẫn đầu danh mục</div></div>', unsafe_allow_html=True)

            pk4_val = "🔒 Ẩn" if not can_cogs else f"{loss_sku_rate:.1f}%"
            pk4_sub = "Chỉ Leader/Director" if not can_cogs else f"{loss_sku_cnt} mã lợi nhuận âm"
            pk4.markdown(f'<div class="kpi-card danger"><div class="kpi-title">Tỷ lệ SKU bán lỗ</div><div class="kpi-value">{pk4_val}</div><div class="kpi-delta-neg">{pk4_sub}</div></div>', unsafe_allow_html=True)

            pk5.markdown(f'<div class="kpi-card secondary"><div class="kpi-title">Lợi nhuận TB / SKU</div><div class="kpi-value">{fmt_vnd(avg_profit_per_sku, masked=not can_cogs)}</div><div class="kpi-delta-pos">Hiệu quả bình quân mã</div></div>', unsafe_allow_html=True)
            pk6.markdown(f'<div class="kpi-card secondary"><div class="kpi-title">Tháng cao điểm nhất</div><div class="kpi-value">Tháng {peak_month}</div><div class="kpi-delta-pos">Đỉnh mùa vụ mua sắm</div></div>', unsafe_allow_html=True)

            cat_perf = df_filtered.groupby(["category", "segment"], as_index=False, observed=True).agg(
                orders=("order_id", "nunique"), qty=("quantity", "sum"), net_revenue=("net_revenue", "sum"), gross_profit=("gross_profit", "sum")
            )
            cat_perf["margin_pct"] = np.where(cat_perf["net_revenue"] > 0, cat_perf["gross_profit"] / cat_perf["net_revenue"] * 100, 0)

            c_p1, c_p2 = st.columns(2)
            with c_p1:
                st.plotly_chart(px.bar(cat_perf, x="category", y="net_revenue", color="segment", barmode="group", title="Doanh thu theo Danh mục & Phân khúc"), use_container_width=True)
            with c_p2:
                heat_df = df_filtered.pivot_table(index="year", columns="month", values="net_revenue", aggfunc="sum", fill_value=0)
                st.plotly_chart(px.imshow(heat_df, text_auto=".2s", aspect="auto", color_continuous_scale="Teal", title="Bản đồ nhiệt Mùa vụ (Năm × Tháng)"), use_container_width=True)

            st.markdown("#### 📋 Bảng tổng hợp hiệu quả theo Danh mục & Phân khúc")
            show_cat_cols = ["category", "segment", "orders", "qty", "net_revenue"] + (["gross_profit", "margin_pct"] if can_cogs else [])
            render_table_with_summary(cat_perf[show_cat_cols], sum_cols=["orders", "qty", "net_revenue"] + (["gross_profit"] if can_cogs else []), label_col="category")

            if can_cogs:
                st.markdown("#### 🚨 Top 15 Sản phẩm (SKU) bán lỗ sâu nhất")
                top_loss_df = sku_summary.sort_values("gross_profit").head(15)
                render_table_with_summary(top_loss_df, sum_cols=["qty", "net_revenue", "cogs", "gross_profit"], label_col="product_name")

    # ==========================================================================
    # TAB 3: KHUYẾN MÃI & HOÀN TRẢ
    # ==========================================================================
    with tabs[2]:
        if not perms["can_view_revenue"]:
            st.info("🔒 Vai trò **Sysadmin** không truy cập dữ liệu khuyến mãi & hoàn trả nghiệp vụ.")
        else:
            st.subheader("🎁 Chỉ số Hiệu quả Khuyến mãi & Kiểm soát Hoàn trả")
            can_cogs = perms["can_view_cogs"]
            tot_discount = df_filtered["discount_amount"].sum()
            promo_items = df_filtered[df_filtered["has_promo"] == "Có khuyến mãi"]
            non_promo_items = df_filtered[df_filtered["has_promo"] == "Không khuyến mãi"]
            margin_promo = (promo_items["gross_profit"].sum() / promo_items["net_revenue"].sum() * 100) if promo_items["net_revenue"].sum() > 0 else 0
            margin_non_promo = (non_promo_items["gross_profit"].sum() / non_promo_items["net_revenue"].sum() * 100) if non_promo_items["net_revenue"].sum() > 0 else 0

            ret_orders_cnt = int((df_raw_scoped["order_status"] == "returned").sum())
            ret_rate_pct = (ret_orders_cnt / len(df_raw_scoped) * 100) if len(df_raw_scoped) > 0 else 0
            tot_refund = returns_df["refund_amount"].sum() if not returns_df.empty else 0

            rk1, rk2, rk3, rk4, rk5, rk6 = st.columns(6)
            disc_share = (tot_discount / df_filtered["gross_revenue"].sum() * 100) if df_filtered["gross_revenue"].sum() else 0
            rk1.markdown(f'<div class="kpi-card warning"><div class="kpi-title">Tổng ngân sách chiết khấu</div><div class="kpi-value">{fmt_vnd(tot_discount)}</div><div class="kpi-delta-neg">{disc_share:.1f}% DT gộp</div></div>', unsafe_allow_html=True)
            rk2.markdown(f'<div class="kpi-card danger"><div class="kpi-title">Biên LN đơn CÓ KM</div><div class="kpi-value">{"🔒 Ẩn" if not can_cogs else f"{margin_promo:.2f}%"}</div><div class="kpi-delta-neg">Cảnh báo lỗ do giảm giá sâu</div></div>', unsafe_allow_html=True)
            rk3.markdown(f'<div class="kpi-card"><div class="kpi-title">Biên LN đơn KHÔNG KM</div><div class="kpi-value">{"🔒 Ẩn" if not can_cogs else f"{margin_non_promo:.2f}%"}</div><div class="kpi-delta-pos">Lợi nhuận thực chất cao</div></div>', unsafe_allow_html=True)
            rk4.markdown(f'<div class="kpi-card warning"><div class="kpi-title">Số dòng hàng bị hoàn</div><div class="kpi-value">{ret_orders_cnt:,}</div><div class="kpi-delta-neg">Trạng thái Returned</div></div>', unsafe_allow_html=True)
            rk5.markdown(f'<div class="kpi-card warning"><div class="kpi-title">Tỷ lệ hoàn trả %</div><div class="kpi-value">{ret_rate_pct:.2f}%</div><div class="kpi-delta-neg">Mục tiêu kiểm soát < 5.0%</div></div>', unsafe_allow_html=True)
            rk6.markdown(f'<div class="kpi-card danger"><div class="kpi-title">Tổng tiền hoàn (Refund)</div><div class="kpi-value">{fmt_vnd(tot_refund, masked=not can_cogs)}</div><div class="kpi-delta-neg">Ghi nhận trên phiếu Returns</div></div>', unsafe_allow_html=True)

            promo_comp = df_filtered.groupby("has_promo", as_index=False, observed=True).agg(
                items=("order_id", "count"), net_revenue=("net_revenue", "sum"), discount=("discount_amount", "sum"), gross_profit=("gross_profit", "sum")
            )
            st.plotly_chart(px.bar(promo_comp, x="has_promo", y=["net_revenue", "discount"], barmode="group", title="Doanh thu thuần & Chiết khấu: Có KM vs Không KM"), use_container_width=True)

    # ==========================================================================
    # TAB 4: KHÁCH HÀNG, KHU VỰC & 5 CHỨC VỤ KINH DOANH
    # ==========================================================================
    with tabs[3]:
        if not perms["can_view_revenue"]:
            st.info("🔒 Vai trò **Sysadmin** không truy cập dữ liệu khách hàng & doanh thu khu vực.")
        else:
            st.subheader("🌍 Chỉ số Khách hàng, Khu vực Địa lý & Hiệu suất 5 Chức vụ Kinh doanh")
            tot_customers = df_filtered["customer_id"].nunique()
            orders_per_cust = (df_filtered["order_id"].nunique() / tot_customers) if tot_customers > 0 else 0
            arpu = (df_filtered["net_revenue"].sum() / tot_customers) if tot_customers > 0 else 0
            reg_df = df_filtered.groupby("region", as_index=False, observed=True).agg(
                customers=("customer_id", "nunique"), orders=("order_id", "nunique"), net_revenue=("net_revenue", "sum"), gross_profit=("gross_profit", "sum")
            )
            ch_df = df_filtered.groupby("acquisition_channel", as_index=False, observed=True).agg(
                customers=("customer_id", "nunique"), orders=("order_id", "nunique"), net_revenue=("net_revenue", "sum")
            ).sort_values("net_revenue", ascending=False)

            ck1, ck2, ck3 = st.columns(3)
            ck1.markdown(f'<div class="kpi-card"><div class="kpi-title">Khách hàng mua hàng</div><div class="kpi-value">{tot_customers:,}</div><div class="kpi-delta-pos">Trong phạm vi quyền</div></div>', unsafe_allow_html=True)
            ck2.markdown(f'<div class="kpi-card"><div class="kpi-title">Tần suất mua TB</div><div class="kpi-value">{orders_per_cust:.2f}</div><div class="kpi-delta-pos">Đơn hàng / Khách hàng</div></div>', unsafe_allow_html=True)
            ck3.markdown(f'<div class="kpi-card"><div class="kpi-title">ARPU (DT TB/Khách)</div><div class="kpi-value">{arpu:,.0f}</div><div class="kpi-delta-pos">VNĐ / Khách hàng</div></div>', unsafe_allow_html=True)

            cg1, cg2 = st.columns(2)
            with cg1:
                st.plotly_chart(px.bar(reg_df, x="region", y="net_revenue", title="Doanh thu theo Miền / Khu vực"), use_container_width=True)
            with cg2:
                st.plotly_chart(px.bar(ch_df, x="acquisition_channel", y="net_revenue", color="acquisition_channel", title="Doanh thu theo Kênh Acquisition"), use_container_width=True)

    # ==========================================================================
    # TAB 5: TRAFFIC, ĐỐI SOÁT & QUY TRÌNH PHÊ DUYỆT GIÁ/ĐƠN (SOD)
    # ==========================================================================
    with tabs[4]:
        st.subheader("🔍 Chỉ số Đối soát Trạng thái Đơn hàng & Kiểm soát Phê duyệt (SoD)")
        tot_raw_orders = df_raw_scoped["order_id"].nunique()
        deliv_orders = df_raw_scoped[df_raw_scoped["order_status"] == "delivered"]["order_id"].nunique()
        cancel_orders = df_raw_scoped[df_raw_scoped["order_status"] == "cancelled"]["order_id"].nunique()
        in_transit_orders = df_raw_scoped[df_raw_scoped["order_status"].isin(["shipped", "paid", "created"])]["order_id"].nunique()

        tk1, tk2, tk3, tk4 = st.columns(4)
        tk1.markdown(f'<div class="kpi-card"><div class="kpi-title">Tổng đơn hàng thô</div><div class="kpi-value">{tot_raw_orders:,}</div><div class="kpi-delta-pos">100% đơn phát sinh</div></div>', unsafe_allow_html=True)
        tk2.markdown(f'<div class="kpi-card"><div class="kpi-title">Tỷ lệ Giao thành công</div><div class="kpi-value">{(deliv_orders/tot_raw_orders*100 if tot_raw_orders else 0):.2f}%</div><div class="kpi-delta-pos">{deliv_orders:,} đơn Delivered</div></div>', unsafe_allow_html=True)
        tk3.markdown(f'<div class="kpi-card danger"><div class="kpi-title">Tỷ lệ Hủy đơn (Cancelled)</div><div class="kpi-value">{(cancel_orders/tot_raw_orders*100 if tot_raw_orders else 0):.2f}%</div><div class="kpi-delta-neg">{cancel_orders:,} đơn đã loại khỏi DL sạch</div></div>', unsafe_allow_html=True)
        tk4.markdown(f'<div class="kpi-card secondary"><div class="kpi-title">Đơn đang xử lý / vận chuyển</div><div class="kpi-value">{in_transit_orders:,}</div><div class="kpi-delta-pos">Shipped, Paid, Created</div></div>', unsafe_allow_html=True)

        st.markdown("---")
        st.subheader("🔒 Luồng Đề xuất & Phê duyệt Giá cước / Điều chỉnh Đơn (Khóa theo Trạng thái & SoD)")
        st.caption(
            "Quy tắc: `Staff` không sửa giá hợp đồng; `Leader` chỉ gửi đề xuất khi đơn/bảng giá chưa quyết toán; "
            "`Director` phê duyệt (không tự duyệt đề xuất do chính mình tạo); `Sysadmin` không tham gia duyệt nghiệp vụ."
        )

        if user["role"] in ["Leader", "Director"]:
            with st.form("pricing_req_form"):
                pr1, pr2, pr3, pr4 = st.columns([1.2, 1.3, 1.3, 1.2])
                p_type = pr1.selectbox("Loại điều chỉnh", ["Bảng giá cước vùng", "Giá hợp đồng / chiết khấu"])
                p_scope = pr2.text_input("Phạm vi áp dụng", value=f"{user_region} - Tuyến/Hợp đồng")
                p_change = pr3.text_input("Đề xuất thay đổi", value="+3.0% điều chỉnh chi phí")
                p_lock_state = pr4.selectbox("Trạng thái đơn/hợp đồng hiện tại", ["Đơn chưa quyết toán", "Đã xuất hóa đơn / Quyết toán"])
                if st.form_submit_button("📨 Gửi đề xuất phê duyệt", type="primary"):
                    if p_lock_state == "Đã xuất hóa đơn / Quyết toán" and user["role"] != "Director":
                        st.error("❌ Đơn/hợp đồng đã xuất hóa đơn hoặc quyết toán đã bị khóa. Chỉ Director mới được khởi tạo yêu cầu mở khóa/điều chỉnh sau chốt.")
                    else:
                        new_pid = f"PRC-{len(st.session_state.pricing_requests_db) + 1:03d}"
                        init_status = "Chờ Director duyệt" if user["role"] == "Leader" else "Chờ kiểm soát bổ sung / xác nhận"
                        new_p = pd.DataFrame([{
                            "req_id": new_pid,
                            "item_type": p_type,
                            "target_scope": p_scope,
                            "proposed_change": p_change,
                            "order_locked_status": p_lock_state,
                            "created_by": f"{user['user_id']} ({user['role']})",
                            "status": init_status,
                            "approved_by": "-",
                        }])
                        st.session_state.pricing_requests_db = pd.concat([new_p, st.session_state.pricing_requests_db], ignore_index=True)
                        save_pricing_requests()
                        st.success(f"✅ Đã ghi nhận đề xuất **{new_pid}**.")
                        st.rerun()

        pr_df = st.session_state.pricing_requests_db.copy()
        if not pr_df.empty:
            st.dataframe(pr_df, use_container_width=True, hide_index=True)
            if user["role"] == "Director":
                pending_pr = pr_df[pr_df["status"].str.startswith("Chờ")]
                for idx, r_item in pending_pr.iterrows():
                    is_own_req = str(r_item["created_by"]).startswith(user["user_id"])
                    c_a, c_b, c_c = st.columns([2.5, 0.8, 0.8])
                    c_a.write(f"**{r_item['req_id']}** | {r_item['target_scope']} | {r_item['proposed_change']} (Tạo bởi: {r_item['created_by']})")
                    if is_own_req:
                        c_b.caption("🔒 SoD: Không tự duyệt đề xuất của chính mình")
                    else:
                        if c_b.button("✅ Duyệt", key=f"pr_ok_{r_item['req_id']}"):
                            st.session_state.pricing_requests_db.at[idx, "status"] = "Đã phê duyệt"
                            st.session_state.pricing_requests_db.at[idx, "approved_by"] = f"{user['user_id']} (Director)"
                            save_pricing_requests()
                            st.rerun()
                    if c_c.button("❌ Từ chối", key=f"pr_no_{r_item['req_id']}"):
                        st.session_state.pricing_requests_db.at[idx, "status"] = "Từ chối"
                        st.session_state.pricing_requests_db.at[idx, "approved_by"] = f"{user['user_id']} (Director)"
                        save_pricing_requests()
                        st.rerun()

    # ==========================================================================
    # TAB 6: DỰ BÁO TĂNG TRƯỞNG, MÔ PHỎNG WHAT-IF & DỰ ĐOÁN RỦI RO
    # ==========================================================================
    with tabs[5]:
        if not perms["can_view_revenue"]:
            st.info("🔒 Vai trò **Sysadmin** không truy cập mô hình dự báo kinh doanh & What-If tài chính.")
        else:
            st.subheader("🔮 1. Dự báo Doanh thu & Lợi nhuận 4 Quý tới (Năm 2027)")
            can_cogs = perms["can_view_cogs"]
            q_hist = df_clean_scoped.groupby(["year", "quarter"], as_index=False, observed=True).agg(
                net_revenue=("net_revenue", "sum"), gross_profit=("gross_profit", "sum")
            )
            q_hist["period"] = q_hist["year"].astype(str) + "-" + q_hist["quarter"].astype(str)
            q_hist = q_hist.sort_values("period").reset_index(drop=True)
            q_hist["t"] = np.arange(len(q_hist))

            if len(q_hist) >= 4:
                coef_rev = np.polyfit(q_hist["t"], q_hist["net_revenue"], 1)
                coef_prof = np.polyfit(q_hist["t"], q_hist["gross_profit"], 1)
                seasonal_idx = q_hist.groupby("quarter", observed=True)["net_revenue"].mean() / q_hist["net_revenue"].mean()

                future_rows = []
                last_t = q_hist["t"].max()
                for i, q_name in enumerate(["Q1", "Q2", "Q3", "Q4"], start=1):
                    t_f = last_t + i
                    s_factor = float(seasonal_idx.get(q_name, 1.0))
                    f_rev = max((coef_rev[0] * t_f + coef_rev[1]) * s_factor, 0)
                    f_prof = (coef_prof[0] * t_f + coef_prof[1]) * s_factor
                    future_rows.append({
                        "period": f"2027-{q_name} (Dự báo)",
                        "net_revenue": f_rev,
                        "gross_profit": f_prof,
                        "margin_pct": (f_prof / f_rev * 100) if f_rev > 0 else 0,
                        "type": "Dự báo 2027"
                    })
                df_forecast = pd.DataFrame(future_rows)
                q_hist["type"] = "Thực tế (2017–2026)"

                fk1, fk2, fk3 = st.columns(3)
                fk1.markdown(f'<div class="kpi-card"><div class="kpi-title">Dự báo DT Thuần 2027</div><div class="kpi-value">{fmt_vnd(df_forecast["net_revenue"].sum())}</div><div class="kpi-delta-pos">Theo xu thế hiện tại</div></div>', unsafe_allow_html=True)
                fk2.markdown(f'<div class="kpi-card"><div class="kpi-title">Dự báo LN Gộp 2027</div><div class="kpi-value">{fmt_vnd(df_forecast["gross_profit"].sum(), masked=not can_cogs)}</div><div class="kpi-delta-pos">Kịch bản cơ sở (Baseline)</div></div>', unsafe_allow_html=True)
                top_q_lbl = df_forecast.sort_values("net_revenue", ascending=False).iloc[0]["period"].split()[0]
                fk3.markdown(f'<div class="kpi-card warning"><div class="kpi-title">Quý đỉnh điểm 2027</div><div class="kpi-value">{top_q_lbl}</div><div class="kpi-delta-pos">Cần chuẩn bị tồn kho sớm</div></div>', unsafe_allow_html=True)

                plot_fc = pd.concat([q_hist[["period", "net_revenue", "type"]].tail(16), df_forecast[["period", "net_revenue", "type"]]], ignore_index=True)
                st.plotly_chart(px.bar(plot_fc, x="period", y="net_revenue", color="type", title="Chuỗi Thực tế 4 năm gần nhất & Dự báo 4 Quý năm 2027"), use_container_width=True)

            st.divider()
            st.subheader("⚠️ 2. Dự đoán Rủi ro & Giao việc Xử lý Khép kín")
            pending_cnt = int((st.session_state.users_db["approval_status"] == "Pending").sum())
            risk_df = pd.DataFrame([
                {
                    "Mã Rủi ro": "RSK-01",
                    "Nhóm Rủi ro": "Xung đột lợi ích & thiếu ngưỡng duyệt đơn lớn",
                    "Chỉ số": f"Ngưỡng đồng duyệt >= {APPROVAL_THRESHOLDS['dual_approval_min_vnd']/1e6:.0f} Tr",
                    "Mức độ": "🟠 Cao",
                    "Hành động": "Bắt buộc tách người tạo/duyệt và đồng duyệt với giao dịch vượt hạn mức."
                },
                {
                    "Mã Rủi ro": "RSK-02",
                    "Nhóm Rủi ro": "Rò rỉ giá vốn & dữ liệu xuất ra ngoài",
                    "Chỉ số": f"Giới hạn xuất hiện tại: {perms['export_row_limit']:,} dòng",
                    "Mức độ": "🟡 Trung bình",
                    "Hành động": "Ẩn COGS với Staff, gắn watermark và kiểm tra Export Audit Log định kỳ."
                },
                {
                    "Mã Rủi ro": "RSK-03",
                    "Nhóm Rủi ro": "Tài khoản chờ duyệt hoặc chưa rà soát quyền định kỳ",
                    "Chỉ số": f"Pending: {pending_cnt}",
                    "Mức độ": "🟡 Kiểm soát chặt",
                    "Hành động": "Rà soát quyền định kỳ hàng quý và thu hồi quyền ngay khi chuyển bộ phận/nghỉ việc."
                }
            ])
            render_table_with_summary(risk_df, caption_text="Ma trận rủi ro quản trị & kiểm soát nội bộ")

            with st.form("assign_risk_form"):
                ra1, ra2, ra3, ra4 = st.columns([1.3, 1.4, 1.2, 0.9])
                sel_rsk = ra1.selectbox("Chọn Mã Rủi ro:", risk_df["Mã Rủi ro"] + " - " + risk_df["Nhóm Rủi ro"])
                sel_dept_role = ra2.selectbox("Bộ phận phụ trách:", ["Leader - Vùng East", "Leader - Vùng Central", "Leader - Vùng West", "Sysadmin - IAM & Audit"])
                assignee_in = ra3.text_input("Nhân sự nhận việc:", value="Trưởng nhóm Vận hành")
                deadline_in = ra4.date_input("Hạn xử lý:", value=datetime.now().date() + pd.Timedelta(days=7))
                if st.form_submit_button("🚀 Giao việc & Lưu vào Hệ thống", type="primary"):
                    r_code = sel_rsk.split(" - ")[0]
                    r_title = sel_rsk.split(" - ", 1)[1]
                    new_tk = pd.DataFrame([{
                        "ticket_id": f"ACT-{len(st.session_state.risk_actions_db) + 1:03d}",
                        "risk_code": r_code,
                        "risk_title": r_title,
                        "assigned_role": sel_dept_role,
                        "assignee_name": assignee_in,
                        "deadline": str(deadline_in),
                        "status": "Đang xử lý (In Progress)",
                        "created_by": f"{user['user_id']} ({user['full_name']})",
                        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    }])
                    st.session_state.risk_actions_db = pd.concat([new_tk, st.session_state.risk_actions_db], ignore_index=True)
                    save_risk_actions()
                    st.success(f"✅ Đã tạo phiếu giao việc **{new_tk.iloc[0]['ticket_id']}**.")

            if not st.session_state.risk_actions_db.empty:
                render_table_with_summary(st.session_state.risk_actions_db, label_col="ticket_id")

    # ==========================================================================
    # TAB 7: QUẢN TRỊ DỮ LIỆU, PHÂN VIỆC, RÀ SOÁT QUYỀN & USER
    # ==========================================================================
    with tabs[6]:
        st.subheader("⚙️ Quản trị Dữ liệu, Phân việc, Rà soát Quyền & Audit Log")

        st.markdown("### 📋 1. Bảng Phân công Công việc & KPI 4 Vai trò (50 Nhân sự)")
        if not tasks_df.empty:
            role_filter_task = st.multiselect("Lọc bảng phân việc theo Vai trò:", ["Sysadmin", "Director", "Leader", "Staff"], default=[])
            t_show = tasks_df[tasks_df["role"].isin(role_filter_task)] if role_filter_task else tasks_df
            render_table_with_summary(t_show, sum_cols=["headcount"], label_col="task_id")
        else:
            st.info("Chưa có file phan_viec_50_clean.csv trong thư mục.")

        st.divider()
        st.markdown("### 🛡️ 2. Phê duyệt Tài khoản, Rà soát Định kỳ & Thu hồi Quyền (Access Review / Offboarding)")
        users_df = st.session_state.users_db
        pending_users = users_df[users_df["approval_status"] == "Pending"]

        if perms["can_manage_users"]:
            st.markdown(f"**Tài khoản đang chờ duyệt ({len(pending_users)}):**")
            if pending_users.empty:
                st.success("✅ Hiện không có tài khoản nào đang ở trạng thái Chờ duyệt (Pending).")
            else:
                for idx, p_row in pending_users.iterrows():
                    p1, p2, p3, p4 = st.columns([2.2, 1.5, 0.8, 0.8])
                    p1.write(f"**{p_row['user_id']}** (`{p_row['username']}`) - {p_row['full_name']} ({p_row['email']})")
                    p2.write(f"Vai trò: `{p_row['role']}` | Vùng: `{p_row['assigned_region']}`")
                    if p3.button("✅ Duyệt", key=f"app_{p_row['user_id']}"):
                        st.session_state.users_db.at[idx, "approval_status"] = "Approved"
                        st.session_state.users_db.at[idx, "status"] = "Active"
                        st.session_state.users_db.at[idx, "last_access_review"] = datetime.now().strftime("%Y-%m-%d")
                        save_users_db()
                        st.rerun()
                    if p4.button("🚫 Từ chối", key=f"rej_{p_row['user_id']}"):
                        st.session_state.users_db.at[idx, "approval_status"] = "Rejected"
                        st.session_state.users_db.at[idx, "status"] = "Inactive"
                        save_users_db()
                        st.rerun()

            st.markdown("**Rà soát quyền định kỳ / Thu hồi quyền khi chuyển bộ phận hoặc nghỉ việc:**")
            rev_c1, rev_c2, rev_c3, rev_c4 = st.columns([1.8, 1.2, 1.2, 1.0])
            target_uid = rev_c1.selectbox("Chọn tài khoản:", users_df["user_id"].tolist())
            new_role_sel = rev_c2.selectbox("Vai trò mới:", ["Staff", "Leader", "Director", "Sysadmin"])
            new_status_sel = rev_c3.selectbox("Trạng thái quyền:", ["Approved", "Pending", "Revoked"])
            if rev_c4.button("💾 Cập nhật & Xác nhận rà soát", type="primary"):
                t_idx = users_df.index[users_df["user_id"] == target_uid][0]
                st.session_state.users_db.at[t_idx, "role"] = new_role_sel
                st.session_state.users_db.at[t_idx, "approval_status"] = new_status_sel
                st.session_state.users_db.at[t_idx, "status"] = "Active" if new_status_sel == "Approved" else "Revoked"
                st.session_state.users_db.at[t_idx, "last_access_review"] = datetime.now().strftime("%Y-%m-%d")
                save_users_db()
                st.success(f"✅ Đã cập nhật quyền & ngày rà soát cho **{target_uid}**.")
                st.rerun()
        else:
            st.info("🔒 Chỉ **Sysadmin** mới có quyền phê duyệt tài khoản, rà soát quyền định kỳ và thu hồi quyền.")

        u_cols = [c for c in ["user_id", "username", "full_name", "role", "department", "assigned_region", "approval_status", "last_access_review"] if c in users_df.columns]
        render_table_with_summary(users_df[u_cols], caption_text="Danh sách tài khoản & trạng thái rà soát quyền")

        st.divider()
        st.markdown("### 📤 3. Upload Dữ liệu Phát sinh (Incremental ETL Pipeline)")
        if not perms["can_run_etl"]:
            st.info("🔒 Chỉ **Sysadmin** mới được thực thi nạp dữ liệu phát sinh qua ETL Pipeline để đảm bảo toàn vẹn hệ thống.")
        else:
            up_file = st.file_uploader("Chọn tệp dữ liệu bán hàng mới (.csv hoặc .xlsx)", type=["csv", "xlsx"], key="inc_uploader")
            if up_file is not None:
                try:
                    raw_up = pd.read_csv(up_file) if up_file.name.endswith(".csv") else pd.read_excel(up_file)
                    req_cols = {"order_id", "order_date", "product_id", "quantity", "unit_price", "order_status"}
                    missing_cols = req_cols - set(raw_up.columns)
                    if missing_cols:
                        st.error(f"❌ Thiếu các cột bắt buộc: `{missing_cols}`")
                    else:
                        if st.button("🚀 Chạy Pipeline ETL & Gộp vào Kho", type="primary"):
                            cleaned_up = enrich_sales_features(raw_up)
                            st.session_state.uploaded_new_data = pd.concat([st.session_state.uploaded_new_data, cleaned_up], ignore_index=True)
                            save_incremental_sales(st.session_state.uploaded_new_data)
                            st.success(f"✅ Đã nạp thành công **{len(cleaned_up):,} dòng mới**.")
                            st.rerun()
                except Exception as e:
                    st.error(f"❌ Lỗi đọc tệp: {e}")

        st.divider()
        st.markdown("### 📥 4. Xuất Dữ liệu (Có Giới hạn Dòng, Watermark & Audit Log)")
        row_cap = perms["export_row_limit"]
        wm_tag = perms["watermark_label"]

        ex1, ex2 = st.columns(2)
        with ex1:
            export_scope = st.radio("Phạm vi xuất:", ["Theo bộ lọc hiện tại", "Toàn bộ trong phạm vi quyền"])
            export_fmt = st.radio("Định dạng:", ["CSV (.csv)", "Excel (.xlsx)"])

        df_exp_clean = (df_clean_scoped if export_scope == "Toàn bộ trong phạm vi quyền" else df_filtered).head(row_cap).copy()
        if not perms["can_view_cogs"] and "total_cogs" in df_exp_clean.columns:
            df_exp_clean = df_exp_clean.drop(columns=["total_cogs", "gross_profit", "cogs"], errors="ignore")
        df_exp_clean["audit_watermark"] = wm_tag

        def record_export_log(exp_type, fmt_lbl, r_cnt):
            new_eid = f"EXP-{len(st.session_state.export_audit_log) + 1:03d}"
            row = pd.DataFrame([{
                "export_id": new_eid, "user_id": user["user_id"], "full_name": user["full_name"],
                "role": user["role"], "export_type": exp_type, "file_format": fmt_lbl,
                "row_count": r_cnt, "watermark": wm_tag,
                "applied_filters": f"{export_scope} | {filter_summary_str}",
                "export_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }])
            st.session_state.export_audit_log = pd.concat([row, st.session_state.export_audit_log], ignore_index=True)
            save_audit_logs()

        def convert_df_to_bytes(df_in, is_excel):
            if not is_excel:
                return df_in.to_csv(index=False).encode("utf-8-sig")
            buf = io.BytesIO()
            with pd.ExcelWriter(buf, engine="openpyxl") as w:
                df_in.to_excel(w, index=False)
            return buf.getvalue()

        is_xlsx = export_fmt == "Excel (.xlsx)"
        ext = "xlsx" if is_xlsx else "csv"
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" if is_xlsx else "text/csv"

        with ex2:
            st.info(f"**Số dòng sẽ xuất:** {len(df_exp_clean):,} / tối đa {row_cap:,} dòng | Watermark: `{wm_tag}`")
            file_bytes = convert_df_to_bytes(df_exp_clean, is_xlsx)
            st.download_button(
                f"⬇️ Tải xuống Dữ liệu ({ext.upper()})",
                data=file_bytes,
                file_name=f"SaigonFlex_Export_{user['role']}_{datetime.now().strftime('%Y%m%d')}.{ext}",
                mime=mime,
                on_click=record_export_log,
                args=(f"Xuất dữ liệu ({export_scope})", ext.upper(), len(df_exp_clean))
            )

        if perms["can_view_audit"]:
            st.markdown("#### 📋 Nhật ký Xuất Dữ liệu (Export Audit Log)")
            render_table_with_summary(st.session_state.export_audit_log, sum_cols=["row_count"], label_col="export_id")

            st.markdown("#### 🕒 Nhật ký Đăng nhập Hệ thống (Login Audit Log)")
            render_table_with_summary(st.session_state.login_audit_log)
        else:
            st.info("🔒 Nhật ký hệ thống chi tiết (Export Audit Log & Login Audit Log) chỉ hiển thị cho **Sysadmin** và **Director**.")

# ==============================================================================
# KHỞI CHẠY
# ==============================================================================
init_session_state()
if not st.session_state.authenticated:
    render_login_screen()
else:
    render_dashboard()