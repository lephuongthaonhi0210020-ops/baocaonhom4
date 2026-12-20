import io
import os
import hashlib
from datetime import datetime
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
import importlib.util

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
    .locked-card {
        background: #FFFBEB; border: 1px solid #F59E0B; border-left: 5px solid #D97706;
        border-radius: 12px; padding: 14px 18px; margin: 10px 0; color: #78350F;
    }
    .locked-card .locked-title { font-weight: 700; font-size: 0.98rem; margin-bottom: 4px; }
    .locked-card .locked-desc { font-size: 0.86rem; color: #92400E; }
    .stTabs [aria-selected="true"] { background-color: #0D9488 !important; color: #FFFFFF !important; }
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

# ==============================================================================
# 2. HÀM HIỂN THỊ BẢNG KÈM DÒNG TỔNG CỘNG & ĐẾM TỔNG SỐ DÒNG
# ==============================================================================
def render_locked_block(section_title: str, role: str, detail: str = ""):
    extra = f" — {detail}" if detail else ""
    st.markdown(
        f'<div class="locked-card"><div class="locked-title">🔒 {section_title} — Đã bị khóa</div>'
        f'<div class="locked-desc">Vai trò <b>{role}</b> không được phép xem hoặc thao tác tại khu vực này{extra}.</div></div>',
        unsafe_allow_html=True,
    )

ROLE_DATA_ACCESS = {
    "Staff": {
        "allowed_modes": {"clean", "initial", "current"},
        "allowed_tabs": [7, 0, 1, 2, 3],
        "scope_note": "Chỉ xem dữ liệu sạch/hiện hành thuộc vùng phụ trách; khóa dữ liệu thô, lịch sử sâu, dữ liệu phát sinh chưa duyệt & các phân hệ quản trị/dự báo.",
    },
    "Leader": {
        "allowed_modes": {"clean", "initial", "history", "current", "incremental"},
        "allowed_tabs": [7, 0, 1, 2, 3, 4, 5, 8],
        "scope_note": "Xem dữ liệu lịch sử, hiện tại, phát sinh & phân tích/dự báo/phê duyệt theo vùng; khóa dữ liệu thô hệ thống và khu vực Quản trị User/ETL/Audit của Sysadmin.",
    },
    "Director": {
        "allowed_modes": {"clean", "initial", "history", "current", "incremental"},
        "allowed_tabs": [7, 0, 1, 2, 3, 4, 5, 8],
        "scope_note": "Xem toàn bộ dữ liệu sạch/lịch sử/hiện tại/phát sinh toàn hệ thống & phê duyệt cấp cao; khóa dữ liệu thô chi tiết và khu vực Quản trị User/ETL/Audit của Sysadmin.",
    },
    "Sysadmin": {
        "allowed_modes": {"raw", "clean", "initial", "history", "current", "incremental"},
        "allowed_tabs": [7, 0, 1, 2, 3, 4, 5, 6, 8],
        "scope_note": "Mở khóa toàn bộ 6 tầng dữ liệu (bao gồm dữ liệu thô & phát sinh) và toàn bộ 9 phân hệ chức năng/quản trị.",
    },
}

def is_data_mode_unlocked(role: str, mode_key: str) -> bool:
    return mode_key in ROLE_DATA_ACCESS.get(role, {}).get("allowed_modes", {"clean"})

def is_section_unlocked(role: str, section_key: str) -> bool:
    tab_map = {
        "workflow": 7,
        "overview": 0,
        "products_time": 1,
        "promo_returns": 2,
        "customers_geo": 3,
        "traffic_audit": 4,
        "forecast_risk": 5,
        "admin_users": 6,
        "policy_12m": 8,
    }
    t_idx = tab_map.get(section_key)
    return t_idx in ROLE_DATA_ACCESS.get(role, {}).get("allowed_tabs", [7])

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
# 3. HỆ THỐNG XÁC THỰC, PHÊ DUYỆT TÀI KHOẢN & NHẬT KÝ HOẠT ĐỘNG
# ==============================================================================
def hash_password(pw: str) -> str:
    return hashlib.sha256(pw.encode("utf-8")).hexdigest()

USERS_PERSIST_FILE = "users_50_clean.csv"
LOGIN_LOG_FILE = "audit_login_logs.csv"
EXPORT_LOG_FILE = "audit_export_logs.csv"
NEW_SALES_PERSIST_FILE = "uploaded_sales_incremental.csv"
ACTION_TRACK_FILE = "risk_action_tracking.csv"

def save_incremental_sales(df_new: pd.DataFrame):
    df_save = df_new.copy()
    for col in df_save.columns:
        if str(df_save[col].dtype) == "category":
            df_save[col] = df_save[col].astype(str)
    df_save.to_csv(NEW_SALES_PERSIST_FILE, index=False)

def save_risk_actions():
    st.session_state.risk_actions_db.to_csv(ACTION_TRACK_FILE, index=False)

def save_users_db():
    cols_to_save = [
        "user_id", "username", "password_hash", "full_name", "email", "role", "department",
        "manager_id", "assigned_region", "managed_tables", "status", "hire_date"
    ]
    df_save = st.session_state.users_db.copy()
    df_save["status"] = df_save["approval_status"].map({"Approved": "Active", "Pending": "Pending"}).fillna("Rejected")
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
        default_pw = hash_password(os.getenv("DEMO_PASSWORD", "123456"))
        if os.path.exists("users_50_clean.csv"):
            udf = pd.read_csv("users_50_clean.csv")
            udf["username"] = udf.get("username", udf["user_id"].str.lower())
            udf["password_hash"] = udf["password_hash"].fillna(default_pw) if "password_hash" in udf else default_pw
            udf["approval_status"] = udf["status"].map({"Active": "Approved"}).fillna("Pending")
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
                        "password_hash": default_pw, "approval_status": "Approved"
                    })
            if "USR-051" not in existing_ids:
                sys_rows.append({
                    "user_id": "USR-051", "username": "nhanvien_moi", "full_name": "Trần Văn Mới (Chờ duyệt)",
                    "email": "moi.tv@saigonflex.vn", "role": "Staff", "department": "Xử lý Đơn hàng - East",
                    "manager_id": "USR-008", "assigned_region": "East", "managed_tables": "orders, order_items",
                    "status": "Pending", "hire_date": "2026-12-10",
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
                    "status": "Active", "hire_date": "2017-01-01", "password_hash": default_pw, "approval_status": "Approved"
                },
                {
                    "user_id": "USR-051", "username": "nhanvien_moi", "full_name": "Nhân viên Chờ Duyệt",
                    "email": "pending@saigonflex.vn", "role": "Staff", "department": "CSKH",
                    "manager_id": "USR-015", "assigned_region": "West", "managed_tables": "returns",
                    "status": "Pending", "hire_date": "2026-12-12", "password_hash": default_pw, "approval_status": "Pending"
                },
            ])

    # Tài khoản thử từng cấp; đặt DEMO_ACCOUNTS=0 để tắt khi dùng thật
    if os.getenv("DEMO_ACCOUNTS", "1") != "0":
        udb = st.session_state.users_db
        demo = [{"user_id": uid, "username": name, "full_name": full, "email": f"{name}@demo.vn", "role": role,
                 "department": "Demo", "manager_id": "NONE", "assigned_region": reg, "managed_tables": "orders",
                 "status": "Active", "hire_date": "2026-01-01", "approval_status": "Approved",
                 "password_hash": hash_password(os.getenv("DEMO_PASSWORD", "123456"))}
                for uid, name, full, role, reg in [
                    ("DEMO-S", "staff_demo", "Staff Demo", "Staff", "East"),
                    ("DEMO-L", "leader_demo", "Leader Demo", "Leader", "East"),
                    ("DEMO-M", "manager_demo", "Manager Demo", "Director", "All")]
                if name not in set(udb["username"])]
        if demo:
            st.session_state.users_db = pd.concat([udb, pd.DataFrame(demo)], ignore_index=True)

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
                "file_format", "row_count", "applied_filters", "export_time"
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
# 4. NẠP DỮ LIỆU & PIPELINE XỬ LÝ (TỐI ƯU TỐC ĐỘ)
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
    # Tự động đối chiếu làm giàu thông tin từ bảng danh mục gốc nếu dữ liệu upload thiếu cột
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
# 5. MÀN HÌNH ĐĂNG NHẬP & ĐĂNG KÝ TÀI KHOẢN
# ==============================================================================
def render_login_screen():
    st.markdown("""
    <div class="top-banner" style="text-align:center;">
        <h2>🔐 HỆ THỐNG PHÂN TÍCH BÁN HÀNG & ĐIỀU HÀNH DOANH NGHIỆP SAIGONFLEX (2017–2026)</h2>
        <p>Cổng xác thực phân quyền 4 cấp (Sysadmin • Director • Leader • Staff) & Nhật ký kiểm toán dữ liệu</p>
    </div>
    """, unsafe_allow_html=True)

    _, col_center, _ = st.columns([1.1, 1.4, 1.1])
    with col_center:
        tab_login, tab_register = st.tabs(["🔑 Đăng nhập Hệ thống", "📝 Đăng ký Tài khoản mới"])

        with tab_login:
            with st.form("login_form"):
                username_in = st.text_input("Tên đăng nhập hoặc Mã NV (VD: usr-001, usr-004, usr-008, usr-018, usr-051)")
                password_in = st.text_input("Mật khẩu", type="password")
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
                            log_login_event(user_row["user_id"], user_row["full_name"], user_row["role"], "Bị từ chối (Chờ duyệt - Pending)")
                            st.warning(f"⏳ Tài khoản **{user_row['full_name']} ({user_row['user_id']})** đang ở trạng thái **Chờ duyệt (Pending)**. Vui lòng đăng nhập `usr-001` để phê duyệt tại Tab 7.")
                        else:
                            log_login_event(user_row["user_id"], user_row["full_name"], user_row["role"], "Thành công (Approved)")
                            st.session_state.authenticated = True
                            st.session_state.current_user = user_row.to_dict()
                            st.rerun()

            st.info(
                "**Tài khoản mẫu (Mật khẩu: `123456`):**\n"
                "- `usr-001` (Sysadmin - Toàn quyền & Duyệt tài khoản)\n"
                "- `usr-004` (Director - Khối Vận hành & Đơn hàng)\n"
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
                            "password_hash": hash_password(reg_pw), "approval_status": "Pending",
                        }])
                        st.session_state.users_db = pd.concat([st.session_state.users_db, new_user_row], ignore_index=True)
                        save_users_db()
                        log_login_event(new_uid, reg_name, reg_role, "Đăng ký mới (Trạng thái: Chờ duyệt)")
                        st.success(f"✅ Đã tạo tài khoản **{new_uid}** (Tên đăng nhập: `{reg_user.strip().lower()}`) ở trạng thái **Chờ duyệt (Pending)**.")

# ==============================================================================
# 6. HÀM HỖ TRỢ & GIAO DIỆN CHÍNH DASHBOARD
# ==============================================================================
def fmt_vnd(val):
    if abs(val) >= 1e9:
        return f"{val/1e9:,.2f} Tỷ"
    elif abs(val) >= 1e6:
        return f"{val/1e6:,.2f} Tr"
    return f"{val:,.0f}"

def reset_all_filters():
    for k in ("f_week_range", "f_groups"):
        st.session_state.pop(k, None)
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
    df_raw_base, df_clean_base, returns_df, tasks_df = load_base_datasets()

    new_df = st.session_state.uploaded_new_data
    if not new_df.empty:
        df_raw_all = pd.concat([df_raw_base, new_df], ignore_index=True)
        df_clean_all = pd.concat([df_clean_base, new_df[~new_df["order_status"].isin(["cancelled", "returned"])]], ignore_index=True)
    else:
        df_raw_all = df_raw_base
        df_clean_all = df_clean_base

    user_region = user.get("assigned_region", "All")
    if user["role"] in ["Leader", "Staff"] and user_region not in ["All", "NONE", ""]:
        df_raw_scoped = df_raw_all[df_raw_all["region"] == user_region]
        df_clean_scoped = df_clean_all[df_clean_all["region"] == user_region]
    else:
        df_raw_scoped = df_raw_all
        df_clean_scoped = df_clean_all

    # Chuẩn bị 6 tập dữ liệu chuẩn của hệ thống (không trùng lặp, rõ ràng định nghĩa)
    # 1. Dữ liệu thô: Toàn bộ giao dịch phát sinh gốc + upload (bao gồm cả cancelled, returned)
    # 2. Dữ liệu xử lý ban đầu: Dữ liệu sạch gốc trước khi cộng thêm dữ liệu phát sinh mới upload
    # 3. Dữ liệu lịch sử: Dữ liệu sạch giai đoạn 2017–2021
    # 4. Dữ liệu hiện tại: Dữ liệu sạch giai đoạn 2022–2026
    # 5. Dữ liệu phát sinh: Dữ liệu mới được upload bổ sung qua ETL
    # 6. Dữ liệu sạch: Toàn bộ dữ liệu hợp lệ hiện hành (Xử lý ban đầu + Phát sinh hợp lệ)
    if user["role"] in ["Leader", "Staff"] and user_region not in ["All", "NONE", ""]:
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
    requested_mode = st.session_state.data_mode
    requested_mode_label, requested_df = DATA_MODE_MAP[requested_mode]
    data_mode_locked = not is_data_mode_unlocked(user["role"], requested_mode)
    if data_mode_locked:
        active_mode_label = f"{requested_mode_label} (🔒 Bị khóa)"
        active_df = active_df_fallback = DATA_MODE_MAP["clean"][1].iloc[0:0]
    else:
        active_mode_label, active_df = requested_mode_label, requested_df

    # SIDEBAR BỘ LỌC ĐA CHIỀU
    with st.sidebar:
        st.markdown(f"### 👤 {user['full_name']}")
        st.caption(f"Mã: **{user['user_id']}** | Vai trò: **{user['role']}** | Vùng: **{user_region}**")
        if st.button("🚪 Đăng xuất", use_container_width=True):
            handle_logout()

        st.divider()
        st.markdown("### 🎛️ BỘ LỌC ĐA CHIỀU")
        st.caption("Không chọn ô nào = Lấy toàn bộ dữ liệu")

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
        wk_from, wk_to = st.slider("Từ tuần – đến tuần", 1, 53, (1, 53), key="f_week_range")
        sel_weeks = [] if (wk_from, wk_to) == (1, 53) else list(range(wk_from, wk_to + 1))
        sel_groups = st.multiselect("Nhóm kênh", ["Trả phí", "Tự nhiên", "Email", "Giới thiệu", "Khác"], key="f_groups")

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

    if sel_groups:
        groups = {"paid_search": "Trả phí", "social_media": "Trả phí", "organic_search": "Tự nhiên",
                  "direct": "Tự nhiên", "email_campaign": "Email", "referral": "Giới thiệu"}
        mask &= active_df["acquisition_channel"].astype(str).map(groups).fillna("Khác").isin(sel_groups)

    df_filtered = active_df[mask]

    filter_summary_str = (
        f"Nguồn: {active_mode_label} | "
        f"Năm: {sel_years if sel_years else 'Tất cả'} | Quý: {sel_quarters if sel_quarters else 'Tất cả'} | "
        f"Tháng: {sel_months if sel_months else 'Tất cả'} | Tuần: {sel_weeks if sel_weeks else 'Tất cả'}"
    )

    # TOP BANNER & STATUS BAR
    st.markdown("""
    <div class="top-banner">
        <h2>📊 SAIGONFLEX EXECUTIVE SALES & OPERATIONS INTELLIGENCE (2017 – 2026)</h2>
        <p>Hệ thống giám sát Doanh thu • Lợi nhuận gộp • Dự báo Tăng trưởng • Cảnh báo Rủi ro & Quản trị Phân quyền</p>
    </div>
    """, unsafe_allow_html=True)

    # Thanh chuyển đổi nhanh 6 tầng dữ liệu của hệ thống + Đặt lại bộ lọc (Lược bỏ nút Đăng xuất trùng lặp với Sidebar)
    mode_options = list(DATA_MODE_MAP.keys())
    sb_col1, sb_col2, sb_col3 = st.columns([2.1, 1.3, 0.6])
    with sb_col1:
        yr_lbl = ", ".join(map(str, sel_years)) if sel_years else "Tất cả"
        qt_lbl = ", ".join(sel_quarters) if sel_quarters else "Tất cả"
        mo_lbl = ", ".join(map(str, sel_months)) if sel_months else "Tất cả"
        wk_lbl = ", ".join(map(str, sel_weeks)) if sel_weeks else "Tất cả"
        status_html = (
            f'<div class="status-bar"><span class="badge-teal">● ĐANG HIỂN THỊ</span>'
            f'<b>Nguồn:</b> {active_mode_label} &nbsp;|&nbsp; <b>Đang lọc:</b> {len(df_filtered):,} dòng &nbsp;|&nbsp; '
            f'<b>Năm:</b> {yr_lbl} &nbsp;|&nbsp; <b>Quý:</b> {qt_lbl} &nbsp;|&nbsp; <b>Tháng:</b> {mo_lbl} &nbsp;|&nbsp; <b>Tuần:</b> {wk_lbl}</div>'
        )
        st.markdown(status_html, unsafe_allow_html=True)

    with sb_col2:
        chosen_mode = st.selectbox(
            "Chọn tầng dữ liệu hiển thị:",
            options=mode_options,
            index=mode_options.index(st.session_state.data_mode),
            format_func=lambda k: (f"📂 {DATA_MODE_MAP[k][0]}" if is_data_mode_unlocked(user["role"], k) else f"🔒 {DATA_MODE_MAP[k][0]} (Khóa)"),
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

    # 6 Ô THỐNG KÊ TỔNG QUAN 6 TẦNG DỮ LIỆU CỦA HỆ THỐNG (KHÔNG TRÙNG LẶP)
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
    LABELS = ['1️⃣ Tổng quan', '2️⃣ Sản phẩm & Thời gian', '3️⃣ Khuyến mãi & Hoàn trả', '4️⃣ Khách hàng & Khu vực', '5️⃣ Traffic & Đối soát', '6️⃣ Dự báo, What-if & Rủi ro', '7️⃣ Quản trị Dữ liệu, Phân việc & User', '8️⃣ Phê duyệt', '9️⃣ Mô hình & Chính sách']
    with st.expander(f"🛡️ Ma trận Phân quyền theo Chức vụ — Đang đăng nhập: {user['role']} ({user['full_name']})", expanded=False):
        role_info = ROLE_DATA_ACCESS.get(user["role"], ROLE_DATA_ACCESS["Staff"])
        st.info(f"**Quyền hiện tại của {user['role']}:** {role_info['scope_note']}")
        all_mode_names = {
            "clean": "Dữ liệu sạch",
            "initial": "DL xử lý ban đầu",
            "history": "Dữ liệu lịch sử (2017–2021)",
            "current": "Dữ liệu hiện tại (2022–2026)",
            "incremental": "Dữ liệu phát sinh",
            "raw": "Dữ liệu thô",
        }
        matrix_rows = []
        for r_name, cfg in ROLE_DATA_ACCESS.items():
            m_open = ", ".join([all_mode_names[m] for m in ["clean", "initial", "history", "current", "incremental", "raw"] if m in cfg["allowed_modes"]])
            m_lock = ", ".join([all_mode_names[m] for m in ["clean", "initial", "history", "current", "incremental", "raw"] if m not in cfg["allowed_modes"]]) or "Không có"
            t_open = ", ".join([LABELS[i].split(" ", 1)[1] for i in cfg["allowed_tabs"]])
            t_lock = ", ".join([LABELS[i].split(" ", 1)[1] for i in range(len(LABELS)) if i not in cfg["allowed_tabs"]]) or "Không có"
            matrix_rows.append({
                "Chức vụ": ("👉 " + r_name) if r_name == user["role"] else r_name,
                "🔓 Tầng dữ liệu được xem": m_open,
                "🔒 Tầng dữ liệu bị khóa": m_lock,
                "🔓 Tab được mở": t_open,
                "🔒 Tab bị khóa": t_lock,
            })
        st.dataframe(pd.DataFrame(matrix_rows), use_container_width=True, hide_index=True)

    if data_mode_locked:
        render_locked_block(
            f"Tầng dữ liệu: {requested_mode_label}",
            user["role"],
            f"vai trò {user['role']} không được phép truy cập tầng dữ liệu này. Hãy chọn lại tầng dữ liệu được mở khóa ở thanh phía trên."
        )

    # TRỢ LÝ HỎI - ĐÁP DỮ LIỆU TIẾNG VIỆT (DATA COPILOT)
    with st.expander("🤖 Trợ lý Hỏi – Đáp Dữ liệu Thông minh (AI Data Copilot — Hỏi nhanh KPI bằng tiếng Việt)", expanded=False):
        cp_c1, cp_c2 = st.columns([3, 1.2])
        with cp_c1:
            user_q = st.text_input(
                "Nhập câu hỏi phân tích trên tập dữ liệu đang lọc (VD: 'Top 5 sản phẩm lỗ nhất?', 'Doanh thu theo miền?', 'Tỷ lệ hoàn trả?', 'Kênh nào hiệu quả nhất?'):",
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
            ql = active_q.lower()
            if "lỗ" in ql or "sku" in ql or "sản phẩm" in ql:
                top_bad_sku = df_filtered.groupby(["product_id", "product_name", "category"], as_index=False, observed=True).agg(
                    qty=("quantity", "sum"), net_revenue=("net_revenue", "sum"), gross_profit=("gross_profit", "sum")
                ).sort_values("gross_profit").head(5)
                st.success(f"💡 **Kết quả phân tích cho:** *{active_q}* — Dưới đây là Top 5 mã SKU có lợi nhuận gộp thấp nhất trong tập lọc:")
                st.dataframe(top_bad_sku, use_container_width=True, hide_index=True)
            elif "miền" in ql or "khu vực" in ql or "region" in ql:
                reg_ans = df_filtered.groupby("region", as_index=False, observed=True).agg(
                    orders=("order_id", "nunique"), net_revenue=("net_revenue", "sum"), gross_profit=("gross_profit", "sum")
                ).sort_values("net_revenue", ascending=False)
                reg_ans["margin_pct"] = np.where(reg_ans["net_revenue"] > 0, reg_ans["gross_profit"] / reg_ans["net_revenue"] * 100, 0)
                best_r = reg_ans.iloc[0]
                st.success(f"💡 **Miền dẫn đầu là {best_r['region']}** với doanh thu thuần **{fmt_vnd(best_r['net_revenue'])}** và biên lợi nhuận **{best_r['margin_pct']:.2f}%**.")
                st.dataframe(reg_ans, use_container_width=True, hide_index=True)
            elif "kênh" in ql or "channel" in ql:
                ch_ans = df_filtered.groupby("acquisition_channel", as_index=False, observed=True).agg(
                    orders=("order_id", "nunique"), net_revenue=("net_revenue", "sum"), gross_profit=("gross_profit", "sum")
                ).sort_values("net_revenue", ascending=False)
                st.success(f"💡 **Kênh hiệu quả nhất là `{ch_ans.iloc[0]['acquisition_channel']}`** đạt **{fmt_vnd(ch_ans.iloc[0]['net_revenue'])}**.")
                st.dataframe(ch_ans, use_container_width=True, hide_index=True)
            elif "khuyến mãi" in ql or "promo" in ql or "giảm giá" in ql:
                pr_ans = df_filtered.groupby("has_promo", as_index=False, observed=True).agg(
                    orders=("order_id", "nunique"), discount=("discount_amount", "sum"), net_revenue=("net_revenue", "sum"), gross_profit=("gross_profit", "sum")
                )
                pr_ans["margin_pct"] = np.where(pr_ans["net_revenue"] > 0, pr_ans["gross_profit"] / pr_ans["net_revenue"] * 100, 0)
                st.success("💡 **Đối chiếu hiệu quả Khuyến mãi:**")
                st.dataframe(pr_ans, use_container_width=True, hide_index=True)
            else:
                tot_r = df_filtered["net_revenue"].sum()
                tot_p = df_filtered["gross_profit"].sum()
                mg = (tot_p / tot_r * 100) if tot_r > 0 else 0
                st.success(
                    f"💡 **Tóm tắt nhanh phạm vi hiện tại:** Tổng cộng **{df_filtered['order_id'].nunique():,} đơn hàng**, "
                    f"Doanh thu thuần đạt **{fmt_vnd(tot_r)}**, Lợi nhuận gộp **{fmt_vnd(tot_p)}** (Biên LN: **{mg:.2f}%**)."
                )

    # 7 TAB CHỨC NĂNG
    allowed_set = set(ROLE_DATA_ACCESS.get(user["role"], ROLE_DATA_ACCESS["Staff"])["allowed_tabs"])
    tab_order = [7, 0, 1, 2, 3, 4, 5, 6, 8]
    tab_titles = [
        f"{LABELS[i].split(' ', 1)[1]}" if i in allowed_set else f"🔒 {LABELS[i].split(' ', 1)[1]}"
        for i in tab_order
    ]
    T = dict(zip(tab_order, st.tabs(tab_titles)))

    # ==========================================================================
    # TAB 1: TỔNG QUAN
    # ==========================================================================
    if 0 in T:
        with T[0]:
            if 0 not in allowed_set:
                render_locked_block("Tổng quan", user["role"], "chỉ mở cho Staff, Leader, Director và Sysadmin")
            else:
                if df_filtered.empty:
                    st.warning("Không có dữ liệu khớp với bộ lọc hiện tại.")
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

                    st.subheader("🎯 Nhóm 1: Chỉ số cốt lõi (Executive Overview)")
                    k1, k2, k3, k4, k5, k6 = st.columns(6)
                    k1.markdown(f'<div class="kpi-card"><div class="kpi-title">Doanh thu thuần</div><div class="kpi-value">{fmt_vnd(net_rev)}</div><div class="kpi-delta-pos">Sau giảm giá & hủy/hoàn</div></div>', unsafe_allow_html=True)
                    k2.markdown(f'<div class="kpi-card"><div class="kpi-title">Lợi nhuận gộp</div><div class="kpi-value">{fmt_vnd(gross_profit)}</div><div class="kpi-delta-pos">Net Rev - COGS</div></div>', unsafe_allow_html=True)
                    m_cls = "kpi-delta-pos" if margin_pct >= 8 else "kpi-delta-neg"
                    k3.markdown(f'<div class="kpi-card"><div class="kpi-title">Biên lợi nhuận %</div><div class="kpi-value">{margin_pct:.2f}%</div><div class="{m_cls}">Mục tiêu: >= 8.0%</div></div>', unsafe_allow_html=True)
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
                    s3.markdown(f'<div class="kpi-card secondary"><div class="kpi-title">Giá vốn (COGS)</div><div class="kpi-value">{fmt_vnd(cogs_val)}</div><div class="kpi-delta-neg">{(cogs_val/net_rev*100 if net_rev else 0):.1f}% DT thuần</div></div>', unsafe_allow_html=True)
                    s4.markdown(f'<div class="kpi-card secondary"><div class="kpi-title">Doanh thu TB / ngày</div><div class="kpi-value">{fmt_vnd(rev_per_day)}</div><div class="kpi-delta-pos">Trên {num_days:,} ngày</div></div>', unsafe_allow_html=True)
                    s5.markdown(f'<div class="kpi-card secondary"><div class="kpi-title">Số SP bán lỗ</div><div class="kpi-value">{loss_prod_cnt} / {tot_prod_cnt}</div><div class="kpi-delta-neg">Chiếm {loss_prod_cnt/tot_prod_cnt*100:.1f}% SP</div></div>', unsafe_allow_html=True)
                    s6.markdown(f'<div class="kpi-card secondary"><div class="kpi-title">Số tháng/kỳ lỗ</div><div class="kpi-value">{loss_month_cnt} / {len(month_grp)}</div><div class="kpi-delta-neg">Lợi nhuận gộp < 0</div></div>', unsafe_allow_html=True)

                    st.subheader("📈 Biểu đồ kết hợp: Doanh thu thuần & Lợi nhuận gộp theo chu kỳ (2017–2026)")
                    granularity = st.radio("Chọn kỳ phân tích:", ["Tháng (Year-Month)", "Quý (Year-Quarter)", "Năm (Year)", "Tuần (Year-Week)"], horizontal=True)
                    t_col = {"Tháng (Year-Month)": "year_month", "Quý (Year-Quarter)": "year_quarter", "Năm (Year)": "year", "Tuần (Year-Week)": "year_week"}[granularity]
                    ts_df = df_filtered.groupby(t_col, as_index=False, observed=True).agg(net_revenue=("net_revenue", "sum"), gross_profit=("gross_profit", "sum")).sort_values(t_col)

                    # Phát hiện bất thường tự động (Anomaly Detection bằng Z-Score)
                    rev_mean = ts_df["net_revenue"].mean()
                    rev_std = ts_df["net_revenue"].std()
                    if pd.notna(rev_std) and rev_std > 0:
                        ts_df["z_score"] = (ts_df["net_revenue"] - rev_mean) / rev_std
                    else:
                        ts_df["z_score"] = 0.0
                    anomalies = ts_df[ts_df["z_score"].abs() >= 1.8].copy()

                    fig_combo = make_subplots(specs=[[{"secondary_y": True}]])
                    fig_combo.add_trace(go.Bar(x=ts_df[t_col].astype(str), y=ts_df["net_revenue"], name="Doanh thu thuần", marker_color="#0D9488", opacity=0.85), secondary_y=False)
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
                            anomalies[[t_col, "net_revenue", "gross_profit", "z_score", "Loại biến động"]].rename(
                                columns={t_col: "Kỳ", "net_revenue": "Doanh thu thuần", "gross_profit": "Lợi nhuận gộp", "z_score": "Chỉ số Z-Score"}
                            ),
                            use_container_width=True,
                            hide_index=True
                        )

                    st.markdown("---")
                    col_wf, col_pop = st.columns([1.25, 1])

                    with col_wf:
                        st.subheader("🌊 Biểu đồ Thác nước Lợi nhuận (Profit Waterfall)")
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

                            pop_rows = []
                            for metric_name, val_a, val_b in [
                                ("Doanh thu thuần", df_a["net_revenue"].sum(), df_b["net_revenue"].sum()),
                                ("Lợi nhuận gộp", df_a["gross_profit"].sum(), df_b["gross_profit"].sum()),
                                ("Số đơn hàng", df_a["order_id"].nunique(), df_b["order_id"].nunique()),
                                ("Sản lượng bán", df_a["quantity"].sum(), df_b["quantity"].sum()),
                            ]:
                                diff_pct = ((val_a - val_b) / val_b * 100) if val_b != 0 else 0.0
                                pop_rows.append({
                                    "Chỉ tiêu": metric_name,
                                    f"Kỳ {p_curr}": f"{val_a:,.0f}",
                                    f"Kỳ {p_prev}": f"{val_b:,.0f}",
                                    "Chênh lệch %": f"{diff_pct:+.2f}%"
                                })
                            st.dataframe(pd.DataFrame(pop_rows), use_container_width=True, hide_index=True)

                    exec_html = f"""
                    <html><head><meta charset='utf-8'><style>
                    body {{ font-family: Arial, sans-serif; padding: 24px; color: #1E293B; }}
                    h1 {{ color: #0F766E; }} table {{ border-collapse: collapse; width: 100%; margin-top: 16px; }}
                    th, td {{ border: 1px solid #CBD5E1; padding: 8px 12px; text-align: left; }}
                    th {{ background-color: #CCFBF1; color: #0F766E; }}
                    </style></head><body>
                    <h1>BÁO CÁO ĐIỀU HÀNH SAIGONFLEX BI</h1>
                    <p><b>Bộ lọc áp dụng:</b> {filter_summary_str}</p>
                    <table>
                    <tr><th>Chỉ số</th><th>Giá trị</th></tr>
                    <tr><td>Doanh thu thuần</td><td>{net_rev:,.0f} VNĐ</td></tr>
                    <tr><td>Lợi nhuận gộp</td><td>{gross_profit:,.0f} VNĐ</td></tr>
                    <tr><td>Biên lợi nhuận gộp</td><td>{margin_pct:.2f}%</td></tr>
                    <tr><td>Tổng số đơn hợp lệ</td><td>{valid_orders:,} đơn</td></tr>
                    <tr><td>Giá trị trung bình đơn (AOV)</td><td>{aov:,.0f} VNĐ</td></tr>
                    </table></body></html>
                    """
                    st.download_button(
                        label="📄 Xuất Báo cáo Điều hành (Executive HTML Report)",
                        data=exec_html.encode("utf-8"),
                        file_name=f"SaigonFlex_Executive_Report_{datetime.now().strftime('%Y%m%d')}.html",
                        mime="text/html"
                    )

            # ==========================================================================
            # TAB 2: SẢN PHẨM & THỜI GIAN
            # ==========================================================================

    if 1 in T:
        with T[1]:
            if 1 not in allowed_set:
                render_locked_block("Sản phẩm & Thời gian", user["role"], "chỉ mở cho Staff, Leader, Director và Sysadmin")
            else:
                st.subheader("👕 Chỉ số Hiệu suất Danh mục & Mùa vụ Sản phẩm")
                tot_skus = df_filtered["product_id"].nunique()
                tot_units = int(df_filtered["quantity"].sum())
                sku_summary = df_filtered.groupby(["product_id", "product_name", "category", "segment"], as_index=False, observed=True).agg(
                    qty=("quantity", "sum"), net_revenue=("net_revenue", "sum"), cogs=("total_cogs", "sum"), gross_profit=("gross_profit", "sum")
                )
                sku_summary["margin_pct"] = np.where(sku_summary["net_revenue"] > 0, sku_summary["gross_profit"] / sku_summary["net_revenue"] * 100, 0)
                best_sku = sku_summary.sort_values("net_revenue", ascending=False).iloc[0]["product_name"] if not sku_summary.empty else "-"
                loss_sku_rate = (sku_summary["gross_profit"] < 0).mean() * 100 if not sku_summary.empty else 0
                avg_profit_per_sku = sku_summary["gross_profit"].mean() if not sku_summary.empty else 0
                peak_month = int(df_filtered.groupby("month")["net_revenue"].sum().idxmax()) if not df_filtered.empty else 0

                pk1, pk2, pk3, pk4, pk5, pk6 = st.columns(6)
                pk1.markdown(f'<div class="kpi-card"><div class="kpi-title">Số mã SKU phát sinh</div><div class="kpi-value">{tot_skus:,}</div><div class="kpi-delta-pos">Trên 4 danh mục chính</div></div>', unsafe_allow_html=True)
                pk2.markdown(f'<div class="kpi-card"><div class="kpi-title">Tổng sản lượng bán</div><div class="kpi-value">{tot_units:,}</div><div class="kpi-delta-pos">Đơn vị sản phẩm (SP)</div></div>', unsafe_allow_html=True)
                pk3.markdown(f'<div class="kpi-card"><div class="kpi-title">SKU Doanh thu Top 1</div><div class="kpi-value" style="font-size:1.05rem;">{best_sku}</div><div class="kpi-delta-pos">Dẫn đầu danh mục</div></div>', unsafe_allow_html=True)
                pk4.markdown(f'<div class="kpi-card danger"><div class="kpi-title">Tỷ lệ SKU bán lỗ</div><div class="kpi-value">{loss_sku_rate:.1f}%</div><div class="kpi-delta-neg">{(sku_summary["gross_profit"] < 0).sum()} mã lợi nhuận âm</div></div>', unsafe_allow_html=True)
                pk5.markdown(f'<div class="kpi-card secondary"><div class="kpi-title">Lợi nhuận TB / SKU</div><div class="kpi-value">{fmt_vnd(avg_profit_per_sku)}</div><div class="kpi-delta-pos">Hiệu quả bình quân mã</div></div>', unsafe_allow_html=True)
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
                render_table_with_summary(cat_perf, sum_cols=["orders", "qty", "net_revenue", "gross_profit"], label_col="category", caption_text="Tổng hợp toàn bộ phân khúc sản phẩm")

                st.markdown("#### 🚨 Top 15 Sản phẩm (SKU) bán lỗ sâu nhất")
                top_loss_df = sku_summary.sort_values("gross_profit").head(15)
                render_table_with_summary(top_loss_df, sum_cols=["qty", "net_revenue", "cogs", "gross_profit"], label_col="product_name", caption_text="Top 15 mã SKU cần rà soát giá vốn & trần chiết khấu")

                st.markdown("---")
                st.subheader("🧭 Ma trận BCG Danh mục Sản phẩm (Doanh thu vs Biên lợi nhuận %)")
                if not sku_summary.empty:
                    rev_median = sku_summary["net_revenue"].median()
                    margin_target = 8.0

                    cond_bcg = [
                        (sku_summary["net_revenue"] >= rev_median) & (sku_summary["margin_pct"] >= margin_target),
                        (sku_summary["net_revenue"] >= rev_median) & (sku_summary["margin_pct"] < margin_target),
                        (sku_summary["net_revenue"] < rev_median) & (sku_summary["margin_pct"] >= margin_target),
                    ]
                    choice_bcg = [
                        "1. Ngôi sao (Stars - Đẩy mạnh)",
                        "2. Bò sữa (Cash Cows - Tối ưu giá vốn)",
                        "3. Dấu hỏi (Question Marks - Bán chéo)",
                    ]
                    sku_summary["bcg_group"] = np.select(cond_bcg, choice_bcg, default="4. Chó mực (Dogs - Rà soát/Xả kho)")

                    fig_bcg = px.scatter(
                        sku_summary,
                        x="net_revenue",
                        y="margin_pct",
                        size="qty",
                        color="bcg_group",
                        hover_name="product_name",
                        hover_data=["category", "segment", "gross_profit"],
                        title="Phân nhóm chiến lược SKU theo Doanh thu thuần & Biên lợi nhuận %",
                        color_discrete_map={
                            "1. Ngôi sao (Stars - Đẩy mạnh)": "#0D9488",
                            "2. Bò sữa (Cash Cows - Tối ưu giá vốn)": "#0284C7",
                            "3. Dấu hỏi (Question Marks - Bán chéo)": "#F59E0B",
                            "4. Chó mực (Dogs - Rà soát/Xả kho)": "#F43F5E",
                        }
                    )
                    fig_bcg.add_hline(y=margin_target, line_dash="dash", line_color="#64748B", annotation_text="Biên mục tiêu 8%")
                    fig_bcg.add_vline(x=rev_median, line_dash="dash", line_color="#64748B", annotation_text="Trung vị Doanh thu")
                    fig_bcg.update_layout(height=430, template="plotly_white")
                    st.plotly_chart(fig_bcg, use_container_width=True)

            # ==========================================================================
            # TAB 3: KHUYẾN MÃI & HOÀN TRẢ
            # ==========================================================================

    if 2 in T:
        with T[2]:
            if 2 not in allowed_set:
                render_locked_block("Khuyến mãi & Hoàn trả", user["role"], "chỉ mở cho Staff, Leader, Director và Sysadmin")
            else:
                st.subheader("🎁 Chỉ số Hiệu quả Khuyến mãi & Kiểm soát Hoàn trả")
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
                rk2.markdown(f'<div class="kpi-card danger"><div class="kpi-title">Biên LN đơn CÓ KM</div><div class="kpi-value">{margin_promo:.2f}%</div><div class="kpi-delta-neg">Cảnh báo lỗ do giảm giá sâu</div></div>', unsafe_allow_html=True)
                rk3.markdown(f'<div class="kpi-card"><div class="kpi-title">Biên LN đơn KHÔNG KM</div><div class="kpi-value">{margin_non_promo:.2f}%</div><div class="kpi-delta-pos">Lợi nhuận thực chất cao</div></div>', unsafe_allow_html=True)
                rk4.markdown(f'<div class="kpi-card warning"><div class="kpi-title">Số dòng hàng bị hoàn</div><div class="kpi-value">{ret_orders_cnt:,}</div><div class="kpi-delta-neg">Trạng thái Returned</div></div>', unsafe_allow_html=True)
                rk5.markdown(f'<div class="kpi-card warning"><div class="kpi-title">Tỷ lệ hoàn trả %</div><div class="kpi-value">{ret_rate_pct:.2f}%</div><div class="kpi-delta-neg">Mục tiêu kiểm soát < 5.0%</div></div>', unsafe_allow_html=True)
                rk6.markdown(f'<div class="kpi-card danger"><div class="kpi-title">Tổng tiền hoàn (Refund)</div><div class="kpi-value">{fmt_vnd(tot_refund)}</div><div class="kpi-delta-neg">Ghi nhận trên phiếu Returns</div></div>', unsafe_allow_html=True)

                promo_comp = df_filtered.groupby("has_promo", as_index=False, observed=True).agg(
                    items=("order_id", "count"), net_revenue=("net_revenue", "sum"), discount=("discount_amount", "sum"), gross_profit=("gross_profit", "sum")
                )
                promo_comp["margin_pct"] = np.where(promo_comp["net_revenue"] > 0, promo_comp["gross_profit"] / promo_comp["net_revenue"] * 100, 0)

                c_r1, c_r2 = st.columns(2)
                with c_r1:
                    st.plotly_chart(px.bar(promo_comp, x="has_promo", y=["net_revenue", "gross_profit"], barmode="group", title="So sánh Doanh thu & Lợi nhuận: Có KM vs Không KM", color_discrete_sequence=["#0D9488", "#F43F5E"]), use_container_width=True)
                    render_table_with_summary(promo_comp, sum_cols=["items", "net_revenue", "discount", "gross_profit"], label_col="has_promo", caption_text="Đối chiếu hiệu quả khuyến mãi")
                with c_r2:
                    if not returns_df.empty:
                        ret_reason = returns_df.groupby("return_reason", as_index=False).agg(count=("return_id", "count"), refund_amount=("refund_amount", "sum")).sort_values("count", ascending=False)
                        ret_reason["pct"] = ret_reason["count"] / ret_reason["count"].sum() * 100
                        st.plotly_chart(px.pie(ret_reason, names="return_reason", values="count", hole=0.45, title="Cơ cấu Lý do Hoàn trả hàng"), use_container_width=True)
                        render_table_with_summary(ret_reason, sum_cols=["count", "refund_amount"], label_col="return_reason", caption_text="Chi tiết 5 nhóm nguyên nhân hoàn trả")

                st.markdown("---")
                st.subheader("🏷️ Phân tích Chi tiết Hiệu quả Từng Mã Khuyến mãi (Promo ROI & Margin)")
                promo_only = df_filtered[df_filtered["has_promo"] == "Có khuyến mãi"].copy()
                if not promo_only.empty and "promo_id" in promo_only.columns:
                    promo_detail = promo_only.groupby("promo_id", as_index=False, observed=True).agg(
                        orders=("order_id", "nunique"),
                        qty=("quantity", "sum"),
                        gross_revenue=("gross_revenue", "sum"),
                        discount_amount=("discount_amount", "sum"),
                        net_revenue=("net_revenue", "sum"),
                        gross_profit=("gross_profit", "sum"),
                    )
                    promo_detail["margin_pct"] = np.where(
                        promo_detail["net_revenue"] > 0,
                        promo_detail["gross_profit"] / promo_detail["net_revenue"] * 100,
                        0.0
                    )
                    promo_detail["promo_roi"] = np.where(
                        promo_detail["discount_amount"] > 0,
                        promo_detail["gross_profit"] / promo_detail["discount_amount"],
                        0.0
                    )
                    promo_detail = promo_detail.sort_values("gross_profit", ascending=False)
                    render_table_with_summary(
                        promo_detail,
                        sum_cols=["orders", "qty", "gross_revenue", "discount_amount", "net_revenue", "gross_profit"],
                        label_col="promo_id",
                        caption_text="Xếp hạng hiệu quả từng mã Promo (ROI = Lợi nhuận gộp / Ngân sách chiết khấu)"
                    )

            # ==========================================================================
            # TAB 4: KHÁCH HÀNG, KHU VỰC & 5 CHỨC VỤ KINH DOANH
            # ==========================================================================

    if 3 in T:
        with T[3]:
            if 3 not in allowed_set:
                render_locked_block("Khách hàng & Khu vực", user["role"], "chỉ mở cho Staff, Leader, Director và Sysadmin")
            else:
                st.subheader("🌍 Chỉ số Khách hàng, Khu vực Địa lý & Hiệu suất 5 Chức vụ Kinh doanh")
                tot_customers = df_filtered["customer_id"].nunique()
                orders_per_cust = (df_filtered["order_id"].nunique() / tot_customers) if tot_customers > 0 else 0
                arpu = (df_filtered["net_revenue"].sum() / tot_customers) if tot_customers > 0 else 0
                reg_df = df_filtered.groupby("region", as_index=False, observed=True).agg(
                    customers=("customer_id", "nunique"), orders=("order_id", "nunique"), net_revenue=("net_revenue", "sum"), gross_profit=("gross_profit", "sum")
                )
                reg_df["margin_pct"] = np.where(reg_df["net_revenue"] > 0, reg_df["gross_profit"] / reg_df["net_revenue"] * 100, 0)
                top_region = reg_df.sort_values("net_revenue", ascending=False).iloc[0]["region"] if not reg_df.empty else "-"

                ch_df = df_filtered.groupby("acquisition_channel", as_index=False, observed=True).agg(
                    customers=("customer_id", "nunique"), orders=("order_id", "nunique"), net_revenue=("net_revenue", "sum"), gross_profit=("gross_profit", "sum")
                ).sort_values("net_revenue", ascending=False)
                ch_df["margin_pct"] = np.where(ch_df["net_revenue"] > 0, ch_df["gross_profit"] / ch_df["net_revenue"] * 100, 0)
                top_channel = ch_df.iloc[0]["acquisition_channel"] if not ch_df.empty else "-"

                ck1, ck2, ck3, ck4, ck5 = st.columns(5)
                ck1.markdown(f'<div class="kpi-card"><div class="kpi-title">Khách hàng mua hàng</div><div class="kpi-value">{tot_customers:,}</div><div class="kpi-delta-pos">Khách hàng định danh</div></div>', unsafe_allow_html=True)
                ck2.markdown(f'<div class="kpi-card"><div class="kpi-title">Tần suất mua TB</div><div class="kpi-value">{orders_per_cust:.2f}</div><div class="kpi-delta-pos">Đơn hàng / Khách hàng</div></div>', unsafe_allow_html=True)
                ck3.markdown(f'<div class="kpi-card"><div class="kpi-title">ARPU (DT TB/Khách)</div><div class="kpi-value">{arpu:,.0f}</div><div class="kpi-delta-pos">VNĐ / Khách hàng</div></div>', unsafe_allow_html=True)
                ck4.markdown(f'<div class="kpi-card secondary"><div class="kpi-title">Miền dẫn đầu DT</div><div class="kpi-value">{top_region}</div><div class="kpi-delta-pos">Tỷ trọng cao nhất</div></div>', unsafe_allow_html=True)
                ck5.markdown(f'<div class="kpi-card secondary"><div class="kpi-title">Kênh Acquisition Top 1</div><div class="kpi-value" style="font-size:1.1rem;">{top_channel}</div><div class="kpi-delta-pos">Nguồn khách hiệu quả nhất</div></div>', unsafe_allow_html=True)

                cg1, cg2 = st.columns(2)
                with cg1:
                    st.plotly_chart(px.bar(reg_df, x="region", y="net_revenue", color="margin_pct", title="Doanh thu & Biên lợi nhuận theo 3 Miền", color_continuous_scale="Teal"), use_container_width=True)
                    render_table_with_summary(reg_df, sum_cols=["customers", "orders", "net_revenue", "gross_profit"], label_col="region", caption_text="Tổng hợp 3 vùng địa lý (East, Central, West)")
                with cg2:
                    st.plotly_chart(px.bar(ch_df, x="acquisition_channel", y="net_revenue", color="acquisition_channel", title="Doanh thu theo Kênh Acquisition"), use_container_width=True)
                    render_table_with_summary(ch_df, sum_cols=["customers", "orders", "net_revenue", "gross_profit"], label_col="acquisition_channel", caption_text="Tổng hợp 6 kênh thu hút khách hàng")

                st.markdown("#### 👥 Hiệu suất theo Đầy đủ 5 Chức vụ Kinh doanh Phụ trách")
                role_perf = df_filtered.groupby("business_role", as_index=False, observed=True).agg(
                    orders=("order_id", "nunique"), net_revenue=("net_revenue", "sum"), gross_profit=("gross_profit", "sum")
                ).sort_values("business_role")
                role_perf["margin_pct"] = np.where(role_perf["net_revenue"] > 0, role_perf["gross_profit"] / role_perf["net_revenue"] * 100, 0)
                render_table_with_summary(role_perf, sum_cols=["orders", "net_revenue", "gross_profit"], label_col="business_role", caption_text="Đầy đủ 5 chức vụ kinh doanh (3 Vùng Vận hành + 2 Khối Danh mục)")

                st.markdown("---")
                st.subheader("💎 Phân khúc Khách hàng RFM & Xuất Tệp Remarketing")
                if not df_filtered.empty:
                    snap_date = df_filtered["order_date"].max() + pd.Timedelta(days=1)
                    rfm = df_filtered.groupby("customer_id", as_index=False).agg(
                        recency=("order_date", lambda x: (snap_date - x.max()).days),
                        frequency=("order_id", "nunique"),
                        monetary=("net_revenue", "sum"),
                    )
                    rfm["r_score"] = pd.qcut(rfm["recency"].rank(method="first"), 4, labels=[4, 3, 2, 1]).astype(int)
                    rfm["f_score"] = pd.qcut(rfm["frequency"].rank(method="first"), 4, labels=[1, 2, 3, 4]).astype(int)
                    rfm["m_score"] = pd.qcut(rfm["monetary"].rank(method="first"), 4, labels=[1, 2, 3, 4]).astype(int)
                    rfm["rfm_sum"] = rfm["r_score"] + rfm["f_score"] + rfm["m_score"]

                    rfm_conds = [
                        rfm["rfm_sum"] >= 10,
                        (rfm["rfm_sum"] >= 8) & (rfm["r_score"] >= 3),
                        (rfm["r_score"] <= 2) & (rfm["f_score"] >= 3),
                        rfm["rfm_sum"] >= 6,
                    ]
                    rfm_choices = [
                        "1. Champions (VIP)",
                        "2. Loyal Customers (Trung thành)",
                        "3. At Risk (Cần giữ chân gấp)",
                        "4. Potential Loyalists (Tiềm năng)",
                    ]
                    rfm["segment_rfm"] = np.select(rfm_conds, rfm_choices, default="5. Hibernating (Ngủ đông)")

                    rfm_sum_df = rfm.groupby("segment_rfm", as_index=False).agg(
                        customers=("customer_id", "count"),
                        avg_recency=("recency", "mean"),
                        avg_freq=("frequency", "mean"),
                        total_rev=("monetary", "sum")
                    ).sort_values("segment_rfm")

                    c_rfm1, c_rfm2 = st.columns([1.2, 1])
                    with c_rfm1:
                        st.plotly_chart(
                            px.bar(rfm_sum_df, x="segment_rfm", y="customers", color="total_rev",
                                   title="Phân bổ Khách hàng theo Nhóm RFM", color_continuous_scale="Teal"),
                            use_container_width=True
                        )
                    with c_rfm2:
                        render_table_with_summary(rfm_sum_df, sum_cols=["customers", "total_rev"], label_col="segment_rfm")
                        at_risk_df = rfm[rfm["segment_rfm"] == "3. At Risk (Cần giữ chân gấp)"]
                        st.download_button(
                            label=f"📥 Tải danh sách {len(at_risk_df):,} khách 'At Risk' để Remarketing",
                            data=at_risk_df.to_csv(index=False).encode("utf-8"),
                            file_name="SaigonFlex_AtRisk_Customers.csv",
                            mime="text/csv"
                        )

                    with st.expander("🌐 Xem Biểu đồ Phân cụm Không gian 3D (Recency × Frequency × Monetary)", expanded=False):
                        rfm_sample = rfm.sample(min(len(rfm), 2500), random_state=42)
                        fig_3d = px.scatter_3d(
                            rfm_sample,
                            x="recency",
                            y="frequency",
                            z="monetary",
                            color="segment_rfm",
                            title="Không gian Phân cụm Khách hàng 3D (RFM Multi-Dimensional Clustering)",
                            opacity=0.78
                        )
                        fig_3d.update_layout(height=480)
                        st.plotly_chart(fig_3d, use_container_width=True)

                st.subheader("🔄 Tỷ lệ Giữ chân Khách hàng theo Năm Gia nhập (Yearly Cohort Retention %)")
                if not df_clean_scoped.empty:
                    coh_df = df_clean_scoped[["customer_id", "year"]].drop_duplicates().copy()
                    coh_df["cohort_year"] = coh_df.groupby("customer_id")["year"].transform("min")
                    coh_df["cohort_index"] = coh_df["year"] - coh_df["cohort_year"]
                    cohort_pivot = coh_df.pivot_table(index="cohort_year", columns="cohort_index", values="customer_id", aggfunc="nunique")
                    cohort_size = cohort_pivot.iloc[:, 0]
                    retention_matrix = cohort_pivot.divide(cohort_size, axis=0) * 100
                    retention_matrix.columns = [f"Năm +{c}" for c in retention_matrix.columns]
                    st.plotly_chart(
                        px.imshow(retention_matrix.round(1), text_auto=".1f", aspect="auto", color_continuous_scale="Teal",
                                  title="Ma trận Giữ chân Khách hàng (%) qua các năm"),
                        use_container_width=True
                    )

                st.subheader("🛒 Phân tích Bán chéo (Top 10 Cặp Sản phẩm Thường Mua Chung)")
                multi_orders = df_filtered[["order_id", "product_name"]].drop_duplicates()
                order_counts = multi_orders["order_id"].value_counts()
                valid_multi_ids = order_counts[order_counts >= 2].head(15000).index
                sub_multi = multi_orders[multi_orders["order_id"].isin(valid_multi_ids)]
                if not sub_multi.empty:
                    pairs = sub_multi.merge(sub_multi, on="order_id")
                    pairs = pairs[pairs["product_name_x"] < pairs["product_name_y"]]
                    top_pairs = pairs.groupby(["product_name_x", "product_name_y"], as_index=False).size().sort_values("size", ascending=False).head(10)
                    top_pairs.columns = ["Sản phẩm A", "Sản phẩm B", "Số đơn mua chung"]
                    st.dataframe(top_pairs, use_container_width=True, hide_index=True)

            # ==========================================================================
            # TAB 5: TRAFFIC & ĐỐI SOÁT DỮ LIỆU
            # ==========================================================================

    if 4 in T:
        with T[4]:
            if 4 not in allowed_set:
                render_locked_block("Traffic & Đối soát", user["role"], "chỉ mở cho Leader, Director và Sysadmin (bị khóa với Staff)")
            else:
                st.subheader("🔍 Chỉ số Đối soát Trạng thái Đơn hàng & Hiệu suất Thiết bị")
                tot_raw_orders = df_raw_scoped["order_id"].nunique()
                deliv_orders = df_raw_scoped[df_raw_scoped["order_status"] == "delivered"]["order_id"].nunique()
                cancel_orders = df_raw_scoped[df_raw_scoped["order_status"] == "cancelled"]["order_id"].nunique()
                in_transit_orders = df_raw_scoped[df_raw_scoped["order_status"].isin(["shipped", "paid", "created"])]["order_id"].nunique()

                tk1, tk2, tk3, tk4, tk5 = st.columns(5)
                tk1.markdown(f'<div class="kpi-card"><div class="kpi-title">Tổng đơn hàng thô</div><div class="kpi-value">{tot_raw_orders:,}</div><div class="kpi-delta-pos">100% đơn phát sinh</div></div>', unsafe_allow_html=True)
                tk2.markdown(f'<div class="kpi-card"><div class="kpi-title">Tỷ lệ Giao thành công</div><div class="kpi-value">{(deliv_orders/tot_raw_orders*100 if tot_raw_orders else 0):.2f}%</div><div class="kpi-delta-pos">{deliv_orders:,} đơn Delivered</div></div>', unsafe_allow_html=True)
                tk3.markdown(f'<div class="kpi-card danger"><div class="kpi-title">Tỷ lệ Hủy đơn (Cancelled)</div><div class="kpi-value">{(cancel_orders/tot_raw_orders*100 if tot_raw_orders else 0):.2f}%</div><div class="kpi-delta-neg">{cancel_orders:,} đơn đã loại khỏi DL sạch</div></div>', unsafe_allow_html=True)
                tk4.markdown(f'<div class="kpi-card secondary"><div class="kpi-title">Đơn đang xử lý / vận chuyển</div><div class="kpi-value">{in_transit_orders:,}</div><div class="kpi-delta-pos">Shipped, Paid, Created</div></div>', unsafe_allow_html=True)
                tk5.markdown(f'<div class="kpi-card"><div class="kpi-title">Độ sạch dữ liệu sau lọc</div><div class="kpi-value">{(len(df_clean_scoped)/len(df_raw_scoped)*100 if len(df_raw_scoped) else 0):.2f}%</div><div class="kpi-delta-pos">Khớp đối soát 100%</div></div>', unsafe_allow_html=True)

                status_audit = df_raw_scoped.groupby("order_status", as_index=False, observed=True).agg(
                    orders=("order_id", "nunique"), items=("order_id", "count"), gross_revenue=("gross_revenue", "sum"), net_revenue=("net_revenue", "sum")
                ).sort_values("items", ascending=False)
                status_audit["pct_items"] = status_audit["items"] / status_audit["items"].sum() * 100
                render_table_with_summary(status_audit, sum_cols=["orders", "items", "gross_revenue", "net_revenue"], label_col="order_status", caption_text="Đối soát đầy đủ 6 trạng thái đơn hàng gốc")

                st.markdown("---")
                c_op1, c_op2 = st.columns(2)

                with c_op1:
                    st.subheader("💳 Tỷ lệ Hủy/Hoàn theo Thanh toán × Thiết bị")
                    df_raw_scoped_tmp = df_raw_scoped.copy()
                    df_raw_scoped_tmp["is_bad"] = df_raw_scoped_tmp["order_status"].isin(["cancelled", "returned"])
                    ord_bad = df_raw_scoped_tmp.groupby(["order_id", "payment_method", "device_type"], as_index=False, observed=True).agg(is_bad=("is_bad", "max"))
                    pay_dev = ord_bad.groupby(["payment_method", "device_type"], as_index=False, observed=True).agg(
                        total_orders=("order_id", "count"),
                        bad_orders=("is_bad", "sum")
                    )
                    pay_dev["bad_rate_pct"] = np.where(pay_dev["total_orders"] > 0, pay_dev["bad_orders"] / pay_dev["total_orders"] * 100, 0.0)
                    st.plotly_chart(
                        px.bar(pay_dev, x="payment_method", y="bad_rate_pct", color="device_type", barmode="group",
                               title="Tỷ lệ Hủy + Hoàn (%) theo Phương thức Thanh toán & Thiết bị"),
                        use_container_width=True
                    )

                with c_op2:
                    st.subheader("🏙️ Phân tích Pareto 80/20 Doanh thu theo Thành phố")
                    city_pareto = df_filtered.groupby("city", as_index=False, observed=True).agg(
                        net_revenue=("net_revenue", "sum"),
                        gross_profit=("gross_profit", "sum")
                    ).sort_values("net_revenue", ascending=False).head(25)
                    tot_city_rev = df_filtered["net_revenue"].sum()
                    city_pareto["cum_pct"] = (city_pareto["net_revenue"].cumsum() / tot_city_rev * 100) if tot_city_rev > 0 else 0

                    fig_pareto = make_subplots(specs=[[{"secondary_y": True}]])
                    fig_pareto.add_trace(go.Bar(x=city_pareto["city"].astype(str), y=city_pareto["net_revenue"], name="Doanh thu", marker_color="#0D9488"), secondary_y=False)
                    fig_pareto.add_trace(go.Scatter(x=city_pareto["city"].astype(str), y=city_pareto["cum_pct"], name="Tích lũy %", mode="lines+markers", line=dict(color="#F59E0B", width=2)), secondary_y=True)
                    fig_pareto.add_hline(y=80, line_dash="dash", line_color="#DC2626", secondary_y=True)
                    fig_pareto.update_layout(height=390, template="plotly_white", title="Top 25 Thành phố đóng góp Doanh thu (Quy tắc 80/20)")
                    st.plotly_chart(fig_pareto, use_container_width=True)

            # ==========================================================================
            # TAB 6: DỰ BÁO TĂNG TRƯỞNG, MÔ PHỎNG WHAT-IF & DỰ ĐOÁN RỦI RO
            # ==========================================================================

    if 5 in T:
        with T[5]:
            if 5 not in allowed_set:
                render_locked_block("Dự báo, What-if & Rủi ro", user["role"], "chỉ mở cho Leader, Director và Sysadmin (bị khóa với Staff)")
            else:
                st.subheader("🔮 1. Dự báo Doanh thu & Lợi nhuận 4 Quý tới (Năm 2027)")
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
                    q_hist["margin_pct"] = np.where(q_hist["net_revenue"] > 0, q_hist["gross_profit"] / q_hist["net_revenue"] * 100, 0)

                    fk1, fk2, fk3, fk4 = st.columns(4)
                    fk1.markdown(f'<div class="kpi-card"><div class="kpi-title">Dự báo DT Thuần 2027</div><div class="kpi-value">{fmt_vnd(df_forecast["net_revenue"].sum())}</div><div class="kpi-delta-pos">Tăng trưởng theo xu thế 2022–2026</div></div>', unsafe_allow_html=True)
                    fk2.markdown(f'<div class="kpi-card"><div class="kpi-title">Dự báo LN Gộp 2027</div><div class="kpi-value">{fmt_vnd(df_forecast["gross_profit"].sum())}</div><div class="kpi-delta-pos">Kịch bản cơ sở (Baseline)</div></div>', unsafe_allow_html=True)
                    fc_marg = df_forecast["gross_profit"].sum() / df_forecast["net_revenue"].sum() * 100
                    fk3.markdown(f'<div class="kpi-card secondary"><div class="kpi-title">Biên LN Dự kiến 2027</div><div class="kpi-value">{fc_marg:.2f}%</div><div class="kpi-delta-pos">Trước khi tối ưu What-if</div></div>', unsafe_allow_html=True)
                    top_q_lbl = df_forecast.sort_values("net_revenue", ascending=False).iloc[0]["period"].split()[0]
                    fk4.markdown(f'<div class="kpi-card warning"><div class="kpi-title">Quý đỉnh điểm 2027</div><div class="kpi-value">{top_q_lbl}</div><div class="kpi-delta-pos">Cần chuẩn bị tồn kho sớm</div></div>', unsafe_allow_html=True)

                    plot_fc = pd.concat([q_hist[["period", "net_revenue", "gross_profit", "type"]].tail(16), df_forecast[["period", "net_revenue", "gross_profit", "type"]]], ignore_index=True)
                    fig_fc = px.bar(plot_fc, x="period", y="net_revenue", color="type", title="Chuỗi Thực tế 4 năm gần nhất & Dự báo 4 Quý năm 2027", color_discrete_map={"Thực tế (2017–2026)": "#0D9488", "Dự báo 2027": "#F59E0B"})
                    st.plotly_chart(fig_fc, use_container_width=True)
                    render_table_with_summary(df_forecast[["period", "net_revenue", "gross_profit", "margin_pct"]], sum_cols=["net_revenue", "gross_profit"], label_col="period", caption_text="Bảng số liệu dự báo 4 quý năm 2027")

                st.divider()
                st.subheader("🧮 2. Mô phỏng Kịch bản What-If (Tối ưu Giá, Chiết khấu & COGS)")
                w1, w2, w3 = st.columns(3)
                sim_price = w1.slider("Điều chỉnh Giá bán (%)", -15.0, 20.0, 3.0, 0.5)
                sim_disc = w2.slider("Cắt giảm Chiết khấu KM (%)", 0.0, 80.0, 30.0, 5.0)
                sim_cogs = w3.slider("Tối ưu Giá vốn COGS (%)", -15.0, 10.0, -2.5, 0.5)

                b_gross = df_filtered["gross_revenue"].sum()
                b_disc = df_filtered["discount_amount"].sum()
                b_cogs = df_filtered["total_cogs"].sum()
                b_net = b_gross - b_disc
                b_prof = b_net - b_cogs

                s_net = b_gross * (1 + sim_price / 100.0) - b_disc * (1 - sim_disc / 100.0)
                s_prof = s_net - b_cogs * (1 + sim_cogs / 100.0)
                s_marg = (s_prof / s_net * 100) if s_net > 0 else 0.0

                m1, m2, m3 = st.columns(3)
                m1.metric("Doanh thu thuần mô phỏng", fmt_vnd(s_net), fmt_vnd(s_net - b_net))
                m2.metric("Lợi nhuận gộp mô phỏng", fmt_vnd(s_prof), fmt_vnd(s_prof - b_prof))
                m3.metric("Biên lợi nhuận mới", f"{s_marg:.2f}%", f"{s_marg - (b_prof/b_net*100 if b_net else 0):+.2f}%")

                st.divider()
                st.subheader("⚠️ 3. Dự đoán Rủi ro Tự động & Đề xuất Giải pháp Phòng ngừa")
                cur_margin = (b_prof / b_net * 100) if b_net > 0 else 0
                promo_df_sub = df_filtered[df_filtered["has_promo"] == "Có khuyến mãi"]
                promo_loss_val = promo_df_sub["gross_profit"].sum()
                loss_sku_pct = (df_filtered.groupby("product_id")["gross_profit"].sum() < 0).mean() * 100
                cancel_ret_rate = (df_raw_scoped["order_status"].isin(["cancelled", "returned"]).mean() * 100)
                pending_cnt = int((st.session_state.users_db["approval_status"] == "Pending").sum())

                risk_df = pd.DataFrame([
                    {
                        "Mã Rủi ro": "RSK-01",
                        "Nhóm Rủi ro Dự đoán": "Rủi ro Âm biên do Khuyến mãi & Cộng dồn mã",
                        "Chỉ số Cảnh báo Hiện tại": f"Lỗ từ đơn KM: {fmt_vnd(promo_loss_val)}",
                        "Mức độ": "🔴 Rất Cao" if promo_loss_val < 0 else "🟢 Thấp",
                        "Đề xuất Hành động & Phòng ngừa": "Thiết lập khóa trần chiết khấu tự động (Giá sau giảm >= 1.05 * COGS); tắt tính năng cộng dồn 2 mã khuyến mãi (stackable_flag = 0)."
                    },
                    {
                        "Mã Rủi ro": "RSK-02",
                        "Nhóm Rủi ro Dự đoán": "Rủi ro Bào mòn Lợi nhuận từ Danh mục SKU lỗ",
                        "Chỉ số Cảnh báo Hiện tại": f"{loss_sku_pct:.1f}% SKU đang bán lỗ",
                        "Mức độ": "🔴 Cao" if loss_sku_pct > 20 else "🟡 Trung bình",
                        "Đề xuất Hành động & Phòng ngừa": "Tái định giá tăng 5–8% với các mã Streetwear bán chạy nhưng biên thấp; thanh lý ngừng nhập các mã tồn kho âm biên kéo dài > 2 quý."
                    },
                    {
                        "Mã Rủi ro": "RSK-03",
                        "Nhóm Rủi ro Dự đoán": "Rủi ro Thất thoát Doanh thu do Hủy & Hoàn trả (Wrong Size)",
                        "Chỉ số Cảnh báo Hiện tại": f"Tỷ lệ Hủy/Hoàn: {cancel_ret_rate:.1f}%",
                        "Mức độ": "🟠 Cao" if cancel_ret_rate > 12 else "🟢 Kiểm soát tốt",
                        "Đề xuất Hành động & Phòng ngừa": "Bổ sung bảng quy đổi kích cỡ chuẩn (Size Guide AI) vì 34.86% đơn hoàn do sai size; siết SLA giao hàng vùng Central & East."
                    },
                    {
                        "Mã Rủi ro": "RSK-04",
                        "Nhóm Rủi ro Dự đoán": "Rủi ro Biến động Biên lợi nhuận dưới ngưỡng an toàn (8%)",
                        "Chỉ số Cảnh báo Hiện tại": f"Biên LN hiện tại: {cur_margin:.2f}%",
                        "Mức độ": "🟠 Trung bình" if cur_margin < 8.0 else "🟢 An toàn",
                        "Đề xuất Hành động & Phòng ngừa": "Đẩy mạnh bán chéo danh mục GenZ (biên 15.89%) và Outdoor (biên 10.59%) cho tệp khách hàng mua Streetwear."
                    },
                    {
                        "Mã Rủi ro": "RSK-05",
                        "Nhóm Rủi ro Dự đoán": "Rủi ro Bảo mật Dữ liệu & Phân quyền Truy cập Trái phép",
                        "Chỉ số Cảnh báo Hiện tại": f"Tài khoản chờ duyệt: {pending_cnt}",
                        "Mức độ": "🟡 Kiểm soát chặt",
                        "Đề xuất Hành động & Phòng ngừa": "Duy trì cơ chế khóa mặc định Pending cho tài khoản mới; áp dụng phân quyền theo vùng (RLS) và kiểm toán Export Audit Log hàng tuần."
                    }
                ])
                render_table_with_summary(risk_df, caption_text="Ma trận nhận diện rủi ro & đề xuất hành động tự động theo bộ lọc")

                st.markdown("#### 📌 Giao việc Xử lý Rủi ro Khép kín (Closed-Loop Action Tracking)")
                with st.form("assign_risk_form"):
                    ra1, ra2, ra3, ra4 = st.columns([1.3, 1.4, 1.2, 0.9])
                    sel_rsk = ra1.selectbox("Chọn Mã Rủi ro:", risk_df["Mã Rủi ro"] + " - " + risk_df["Nhóm Rủi ro Dự đoán"])
                    sel_dept_role = ra2.selectbox(
                        "Bộ phận phụ trách:",
                        ["Leader - Vùng East", "Leader - Vùng Central", "Leader - Vùng West", "CV Danh mục Streetwear & GenZ", "CV Danh mục Casual & Outdoor"]
                    )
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
                        st.success(f"✅ Đã tạo phiếu giao việc **{new_tk.iloc[0]['ticket_id']}** cho **{assignee_in}**!")

                if not st.session_state.risk_actions_db.empty:
                    render_table_with_summary(st.session_state.risk_actions_db, label_col="ticket_id", caption_text="Danh sách phiếu hành động xử lý rủi ro đang theo dõi")

            # ==========================================================================
            # TAB 7: QUẢN TRỊ DỮ LIỆU, BẢNG PHÂN VIỆC & USER
            # ==========================================================================

    if 6 in T:
        with T[6]:
            if not is_section_unlocked(user["role"], "admin_users"):
                render_locked_block("Quản trị Dữ liệu, Bảng Phân việc & Hệ thống Tài khoản", user["role"], "chỉ mở cho Sysadmin")
            else:
                st.subheader("⚙️ Quản trị Dữ liệu, Bảng Phân việc & Hệ thống Tài khoản")

                st.markdown("### 📋 1. Bảng Phân công Công việc & KPI 4 Vai trò (50 Nhân sự)")
                if not tasks_df.empty:
                    role_filter_task = st.multiselect("Lọc bảng phân việc theo Vai trò:", ["Sysadmin", "Director", "Leader", "Staff"], default=[])
                    t_show = tasks_df[tasks_df["role"].isin(role_filter_task)] if role_filter_task else tasks_df
                    render_table_with_summary(t_show, sum_cols=["headcount"], label_col="task_id", caption_text="Bảng phân việc chuẩn hóa từ phan_viec_50_clean.csv (Tổng 50 nhân sự)")
                else:
                    st.warning("Chưa tìm thấy file phan_viec_50_clean.csv trong thư mục.")

                st.divider()

                st.markdown("### 🛡️ 2. Quản lý Phê duyệt Tài khoản (Account Approval) & Danh sách Nhân sự (Users)")
                users_df = st.session_state.users_db
                pending_users = users_df[users_df["approval_status"] == "Pending"]

                if user["role"] in ["Sysadmin", "Director"]:
                    st.markdown(f"**Danh sách tài khoản đang chờ phê duyệt ({len(pending_users)}):**")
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
                                save_users_db()
                                st.rerun()
                            if p4.button("🚫 Từ chối", key=f"rej_{p_row['user_id']}"):
                                st.session_state.users_db.at[idx, "approval_status"] = "Rejected"
                                save_users_db()
                                st.rerun()

                u_col1, u_col2 = st.columns(2)
                with u_col1:
                    u_role_f = st.multiselect("Lọc User theo Vai trò:", sorted(users_df["role"].unique().tolist()))
                with u_col2:
                    u_stat_f = st.multiselect("Lọc User theo Trạng thái duyệt:", sorted(users_df["approval_status"].unique().tolist()))

                u_show = users_df.copy()
                if u_role_f:
                    u_show = u_show[u_show["role"].isin(u_role_f)]
                if u_stat_f:
                    u_show = u_show[u_show["approval_status"].isin(u_stat_f)]

                u_cols = ["user_id", "username", "full_name", "email", "role", "department", "assigned_region", "approval_status", "hire_date"]
                render_table_with_summary(u_show[u_cols], caption_text="Danh sách tài khoản hệ thống từ users_50_clean.csv")

                st.divider()

                st.markdown("### 📤 3. Upload & Cập nhật Dữ liệu Bán hàng Mới Phát Sinh (Incremental ETL Pipeline)")
                st.caption(
                    "Tải lên file giao dịch phát sinh mới (.csv hoặc .xlsx). Hệ thống sẽ tự động chuẩn hóa kiểu dữ liệu, "
                    "đối chiếu thông tin sản phẩm/khách hàng/khu vực, tính toán doanh thu – lợi nhuận gộp, lưu trữ vĩnh viễn và cập nhật toàn bộ 7 Tab."
                )

                # Tạo file mẫu chuẩn để người dùng tải về test ngay
                sample_new_df = pd.DataFrame([
                    {
                        "order_id": "ORD-2026-99001", "order_date": "2026-12-24", "customer_id": "CUST-00012",
                        "product_id": "PROD-001", "quantity": 3, "unit_price": 450000, "discount_amount": 30000,
                        "promo_id": "PROMO-01", "order_status": "delivered", "zip": 70000,
                        "payment_method": "e_wallet", "device_type": "mobile"
                    },
                    {
                        "order_id": "ORD-2026-99002", "order_date": "2026-12-25", "customer_id": "CUST-00045",
                        "product_id": "PROD-005", "quantity": 2, "unit_price": 620000, "discount_amount": 0,
                        "promo_id": "", "order_status": "delivered", "zip": 10000,
                        "payment_method": "credit_card", "device_type": "desktop"
                    },
                    {
                        "order_id": "ORD-2026-99003", "order_date": "2026-12-26", "customer_id": "CUST-00088",
                        "product_id": "PROD-010", "quantity": 1, "unit_price": 380000, "discount_amount": 50000,
                        "promo_id": "PROMO-02", "order_status": "cancelled", "zip": 55000,
                        "payment_method": "cod", "device_type": "mobile"
                    }
                ])

                up_t1, up_t2, up_t3 = st.columns([1.4, 1.3, 1.3])
                with up_t1:
                    st.download_button(
                        label="📥 Tải File Mẫu Dữ liệu Phát sinh (.CSV)",
                        data=sample_new_df.to_csv(index=False).encode("utf-8-sig"),
                        file_name="Mau_Du_Lieu_Phat_Sinh_SaigonFlex.csv",
                        mime="text/csv",
                        use_container_width=True
                    )
                with up_t2:
                    st.info(f"📦 Đã nạp bổ sung: **{len(st.session_state.uploaded_new_data):,} dòng** (Lưu tự động)")
                with up_t3:
                    if not st.session_state.uploaded_new_data.empty:
                        if st.button("🗑️ Xóa toàn bộ dữ liệu phát sinh đã nạp", use_container_width=True):
                            st.session_state.uploaded_new_data = pd.DataFrame()
                            if os.path.exists(NEW_SALES_PERSIST_FILE):
                                os.remove(NEW_SALES_PERSIST_FILE)
                            st.success("Đã đặt lại kho về dữ liệu gốc!")
                            st.rerun()

                up_file = st.file_uploader("Chọn tệp dữ liệu bán hàng mới (.csv hoặc .xlsx)", type=["csv", "xlsx"], key="inc_uploader")
                if up_file is not None:
                    try:
                        raw_up = pd.read_csv(up_file) if up_file.name.endswith(".csv") else pd.read_excel(up_file)
                        req_cols = {"order_id", "order_date", "product_id", "quantity", "unit_price", "order_status"}
                        missing_cols = req_cols - set(raw_up.columns)
                        if missing_cols:
                            st.error(f"❌ Thiếu các cột bắt buộc: `{missing_cols}`")
                        else:
                            st.markdown("**Xem trước 5 dòng đầu của tệp vừa tải lên:**")
                            st.dataframe(raw_up.head(5), use_container_width=True, hide_index=True)

                            dedup_opt = st.checkbox("Tự động loại bỏ các dòng trùng lặp (order_id + product_id) đã có trong kho", value=True)
                            if st.button("🚀 Chạy Pipeline ETL Làm sạch, Gộp vào Kho & Cập nhật Dashboard", type="primary"):
                                cleaned_up = enrich_sales_features(raw_up)
                                if dedup_opt and not cleaned_up.empty:
                                    existing_keys = set(
                                        df_raw_all["order_id"].astype(str) + "_" + df_raw_all["product_id"].astype(str)
                                    )
                                    new_keys = cleaned_up["order_id"].astype(str) + "_" + cleaned_up["product_id"].astype(str)
                                    before_cnt = len(cleaned_up)
                                    cleaned_up = cleaned_up[~new_keys.isin(existing_keys)].copy()
                                    dup_removed = before_cnt - len(cleaned_up)
                                else:
                                    dup_removed = 0

                                if cleaned_up.empty:
                                    st.warning("⚠️ Toàn bộ các dòng trong tệp này đã tồn tại trong kho dữ liệu (trùng khóa đơn hàng - sản phẩm).")
                                else:
                                    st.session_state.uploaded_new_data = pd.concat(
                                        [st.session_state.uploaded_new_data, cleaned_up], ignore_index=True
                                    )
                                    save_incremental_sales(st.session_state.uploaded_new_data)
                                    st.success(
                                        f"✅ Đã xử lý ETL và nạp thành công **{len(cleaned_up):,} dòng mới** vào kho! "
                                        f"(Loại bỏ {dup_removed} dòng trùng lặp; tự động tách đơn hủy/hoàn khỏi dữ liệu sạch)."
                                    )
                                    st.rerun()
                    except Exception as e:
                        st.error(f"❌ Lỗi đọc tệp: {e}")

                if not st.session_state.uploaded_new_data.empty:
                    with st.expander("📋 Xem danh sách dữ liệu phát sinh mới đã nạp vào hệ thống", expanded=False):
                        show_inc_cols = [c for c in ["order_id", "order_date", "product_id", "product_name", "category", "region", "quantity", "net_revenue", "gross_profit", "order_status"] if c in st.session_state.uploaded_new_data.columns]
                        render_table_with_summary(
                            st.session_state.uploaded_new_data[show_inc_cols],
                            sum_cols=["quantity", "net_revenue", "gross_profit"],
                            label_col="order_id",
                            caption_text="Dữ liệu phát sinh mới đã qua Pipeline làm sạch"
                        )

                st.divider()
                st.markdown("### 🧬 4. Kiểm soát Chất lượng Dữ liệu (Data Quality Scorecard) & Kiến trúc Kho")
                dq_total = max(len(df_raw_all), 1)
                completeness_pct = (1 - df_raw_all[["order_id", "order_date", "product_id", "net_revenue"]].isna().any(axis=1).mean()) * 100
                validity_pct = ((df_raw_all["quantity"] > 0) & (df_raw_all["unit_price"] >= 0)).mean() * 100
                uniqueness_pct = (df_raw_all.drop_duplicates(subset=["order_id", "product_id"]).shape[0] / dq_total) * 100
                consistency_pct = (df_raw_all["region"].astype(str) != "Unknown").mean() * 100

                dq1, dq2, dq3, dq4 = st.columns(4)
                dq1.metric("1. Tính Đầy đủ (Completeness)", f"{completeness_pct:.2f}%", "Không thiếu trường khóa")
                dq2.metric("2. Tính Hợp lệ (Validity)", f"{validity_pct:.2f}%", "SL > 0 & Giá >= 0")
                dq3.metric("3. Tính Duy nhất (Uniqueness)", f"{uniqueness_pct:.2f}%", "Khóa (Order + SKU)")
                dq4.metric("4. Tính Nhất quán (Consistency)", f"{consistency_pct:.2f}%", "Khớp nối bảng Dimension")

                with st.expander("📐 Xem Sơ đồ Kiến trúc Kho Dữ liệu Star Schema (Fact & Dimensions)", expanded=False):
                    st.markdown("* **Bảng Sự kiện Trung tâm (Fact Tables):**\n  * `order_items` (Chi tiết dòng hàng: `quantity`, `unit_price`, `discount_amount`, `net_revenue`, `gross_profit`)\n  * `orders` (Đơn hàng: `order_id`, `order_date`, `order_status`, `payment_method`, `device_type`)\n* **Các Bảng Chiều (Dimension Tables):**\n  * `products` (`product_id`, `product_name`, `category`, `segment`, `price`, `cogs`)\n  * `customers` (`customer_id`, `acquisition_channel`, phân cụm `RFM`)\n  * `geography` (`zip`, `city`, `region` — East / Central / West)\n  * `promotions` (`promo_id`, ngân sách chiết khấu & kiểm soát trần biên lợi nhuận)\n  * `returns` (`return_id`, `order_id`, `return_reason`, `refund_amount`)\n  * `users` & `audit_logs` (Phân quyền 4 cấp RBAC + RLS theo vùng + Nhật ký truy xuất)")

                st.divider()

                st.markdown("### 📥 5. Xuất Dữ liệu (CSV / Excel) & Nhật ký Kiểm toán (Audit Logs)")
                ex1, ex2, ex3 = st.columns(3)
                with ex1:
                    export_scope = st.radio("Phạm vi xuất:", ["Theo bộ lọc hiện tại", "Toàn bộ kho (2017–2026)"])
                    export_fmt = st.radio("Định dạng:", ["CSV (.csv)", "Excel (.xlsx)"])

                df_exp_raw = df_raw_scoped if export_scope == "Toàn bộ kho (2017–2026)" else df_raw_scoped[df_raw_scoped["order_id"].isin(df_filtered["order_id"])]
                df_exp_clean = df_clean_scoped if export_scope == "Toàn bộ kho (2017–2026)" else df_filtered

                def record_export_log(exp_type, fmt_lbl, r_cnt):
                    new_eid = f"EXP-{len(st.session_state.export_audit_log) + 1:03d}"
                    row = pd.DataFrame([{
                        "export_id": new_eid, "user_id": user["user_id"], "full_name": user["full_name"],
                        "role": user["role"], "export_type": exp_type, "file_format": fmt_lbl,
                        "row_count": r_cnt, "applied_filters": f"{export_scope} | {filter_summary_str}",
                        "export_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    }])
                    st.session_state.export_audit_log = pd.concat([row, st.session_state.export_audit_log], ignore_index=True)
                    save_audit_logs()

                @st.cache_data
                def convert_df_to_bytes(df_in, is_excel):
                    sub = df_in.head(100000)
                    if not is_excel:
                        return sub.to_csv(index=False).encode("utf-8-sig")
                    buf = io.BytesIO()
                    with pd.ExcelWriter(buf, engine="openpyxl") as w:
                        sub.to_excel(w, index=False)
                    return buf.getvalue()

                is_xlsx = export_fmt == "Excel (.xlsx)"
                ext = "xlsx" if is_xlsx else "csv"
                mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" if is_xlsx else "text/csv"

                with ex2:
                    st.info(f"**Dữ liệu thô:** {len(df_exp_raw):,} dòng")
                    if st.button("⚙️ Chuẩn bị tệp Dữ liệu thô"):
                        st.session_state["ready_raw_bytes"] = convert_df_to_bytes(df_exp_raw, is_xlsx)
                    if "ready_raw_bytes" in st.session_state:
                        st.download_button(
                            f"⬇️ Tải xuống Dữ liệu thô ({ext.upper()})",
                            data=st.session_state["ready_raw_bytes"],
                            file_name=f"SaigonFlex_Du_Lieu_Tho.{ext}",
                            mime=mime,
                            on_click=record_export_log,
                            args=("Xuất dữ liệu thô", ext.upper(), len(df_exp_raw))
                        )

                with ex3:
                    st.success(f"**Dữ liệu sạch:** {len(df_exp_clean):,} dòng")
                    if st.button("⚙️ Chuẩn bị tệp Dữ liệu sạch"):
                        st.session_state["ready_clean_bytes"] = convert_df_to_bytes(df_exp_clean, is_xlsx)
                    if "ready_clean_bytes" in st.session_state:
                        st.download_button(
                            f"⬇️ Tải xuống Dữ liệu sạch ({ext.upper()})",
                            data=st.session_state["ready_clean_bytes"],
                            file_name=f"SaigonFlex_Du_Lieu_Sach.{ext}",
                            mime=mime,
                            on_click=record_export_log,
                            args=("Xuất dữ liệu đã làm sạch", ext.upper(), len(df_exp_clean))
                        )

                st.markdown("#### 📋 Nhật ký Xuất Dữ liệu (Export Audit Log)")
                render_table_with_summary(st.session_state.export_audit_log, sum_cols=["row_count"], label_col="export_id", caption_text="Lịch sử tải file dữ liệu")

                st.markdown("#### 🕒 Nhật ký Đăng nhập Hệ thống (Login Audit Log)")
                render_table_with_summary(st.session_state.login_audit_log, caption_text="Lịch sử đăng nhập / đăng xuất & từ chối tài khoản chưa duyệt")

    if 7 in T:
        with T[7]:
            if 7 not in allowed_set:
                render_locked_block("Phê duyệt", user["role"], "không khả dụng cho vai trò này")
            else:
                base = df_raw_base
                st.session_state.base_keys = set(base["order_id"].astype(str) + "_" + base["product_id"].astype(str)) if user["role"] == "Leader" else set()
                render_workflow(user, enrich_sales_features, save_incremental_sales, NEW_SALES_PERSIST_FILE, df_filtered)

    if 8 in T:
        with T[8]:
            render_policy(user, df_clean_scoped, df_filtered)

# LUỒNG PHÊ DUYỆT
import io, sqlite3
from datetime import datetime
import pandas as pd
import streamlit as st

DB = "workflow.db"
BADGE = {"Pending": "🟡 Chờ Leader duyệt", "Rejected": "🔴 Leader từ chối, trả về Staff",
         "Approved": "🟡 Chờ Manager duyệt", "Returned": "🔴 Manager từ chối, trả về Leader",
         "Final": "🟢 Manager đã duyệt"}
REQ = {"order_id", "order_date", "product_id", "quantity", "unit_price", "order_status"}

def run(sql, args=()):
    con = sqlite3.connect(DB, timeout=15)
    try:
        with con:
            con.execute("CREATE TABLE IF NOT EXISTS reports(id INTEGER PRIMARY KEY, owner TEXT, region TEXT,"
                        " title TEXT, content TEXT, data TEXT, status TEXT, note TEXT, updated TEXT)")
            cur = con.execute(sql, args)
            cols = [c[0] for c in cur.description or []]
            return [dict(zip(cols, r)) for r in cur.fetchall()]
    finally:
        con.close()

def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")

def read_upload(up, region):
    df = pd.read_csv(up)
    miss = REQ - set(df.columns)
    if miss:
        raise ValueError(f"Thiếu cột: {sorted(miss)}")
    if region not in ("All", "NONE", "") and ("region" not in df or not (df["region"] == region).all()):
        raise ValueError(f"Mọi dòng phải có cột region = {region}")
    return df.to_csv(index=False)

def commit_data(csv_text, enrich, save, path):
    """Ghi dữ liệu đã duyệt vào kho, bỏ dòng trùng trong phần dữ liệu phát sinh và kho gốc."""
    new = enrich(pd.read_csv(io.StringIO(csv_text)))
    try:
        old = enrich(pd.read_csv(path))
    except FileNotFoundError:
        old = new.iloc[0:0]
    key = lambda d: d["order_id"].astype(str) + "_" + d["product_id"].astype(str)
    base = st.session_state.get("base_keys", set())
    new = new[~key(new).isin(set(key(old)) | base)]
    merged = pd.concat([old, new], ignore_index=True)
    if not merged.empty:
        save(merged)
        st.session_state.uploaded_new_data = merged

def pdf_bytes(df, title):
    from fpdf import FPDF
    from matplotlib import font_manager

    font_path = font_manager.findfont("DejaVu Sans")
    font_bold_path = font_manager.findfont("DejaVu Sans:weight=bold")

    pdf = FPDF(orientation="L")
    pdf.add_font("dv", "", font_path)
    pdf.add_font("dv", "B", font_bold_path)
    pdf.add_page()
    pdf.set_font("dv", "B", size=13)
    pdf.cell(0, 10, str(title), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("dv", "", size=8)

    with pdf.table(first_row_as_headings=True) as table:
        header = table.row()
        for col in df.columns:
            header.cell(str(col))
        for _, r in df.iterrows():
            row = table.row()
            for val in r:
                row.cell(str(val))

    return bytes(pdf.output())

def export_buttons(df, name, user):
    def log(fmt):
        row = {"export_id": f"EXP-{datetime.now():%Y%m%d%H%M%S}", "user_id": user["user_id"],
               "full_name": user["full_name"], "role": user["role"], "export_type": name,
               "file_format": fmt, "row_count": len(df), "applied_filters": "-", "export_time": now()}
        st.session_state.export_audit_log = pd.concat(
            [pd.DataFrame([row]), st.session_state.export_audit_log], ignore_index=True)
        st.session_state.export_audit_log.to_csv("audit_export_logs.csv", index=False)
    xlsx = io.BytesIO()
    df.to_excel(xlsx, index=False)
    files = [("Excel", "xlsx", xlsx.getvalue()), ("CSV", "csv", df.to_csv(index=False).encode("utf-8-sig"))]
    if len(df) <= 500 and importlib.util.find_spec("fpdf") and importlib.util.find_spec("matplotlib"):
        files.append(("PDF", "pdf", pdf_bytes(df, name)))
    for col, (label, ext, data) in zip(st.columns(3), files):
        col.download_button(f"⬇️ {label}", data, f"{name}.{ext}", key=f"{name}_{ext}", on_click=log, args=(label,))

def render_workflow(user, enrich, save, path, df_view):
    role, uid, region = user["role"], user["user_id"], user.get("assigned_region", "All")
    st.subheader("📨 Phê duyệt báo cáo: Staff → Leader → Manager (Director)")
    st.caption({"Staff": "Bạn được: gửi báo cáo, sửa và gửi lại khi bị từ chối.",
                "Leader": "Bạn được: duyệt hoặc từ chối báo cáo của Staff, gửi báo cáo lên Manager, xuất dữ liệu.",
                "Director": "Bạn được: duyệt hoặc trả về báo cáo Leader gửi lên. Không sửa dữ liệu thô.",
                "Sysadmin": "Bạn được: theo dõi trạng thái (chỉ xem)."}.get(role, ""))

    def check_upload(up):
        return read_upload(up, region) if up else ""

    if role in ("Staff", "Leader"):
        boss = "Leader" if role == "Staff" else "Manager"
        with st.expander(f"➕ Tạo báo cáo mới gửi {boss}", expanded=role == "Staff"):
            with st.form("new_report", clear_on_submit=True):
                title = st.text_input("Tiêu đề (bắt buộc)")
                content = st.text_area("Nội dung báo cáo")
                up = st.file_uploader("Dữ liệu đính kèm (CSV, không bắt buộc)", type="csv") if role == "Staff" else None
                if st.form_submit_button(f"📤 Gửi {boss} duyệt"):
                    try:
                        if not title.strip():
                            raise ValueError("Vui lòng nhập tiêu đề.")
                        run("INSERT INTO reports(owner,region,title,content,data,status,note,updated) VALUES(?,?,?,?,?,?,?,?)",
                            (uid, region, title, content, check_upload(up),
                             "Pending" if role == "Staff" else "Approved", "", now()))
                        st.success(f"Đã gửi lên {boss}.")
                    except ValueError as e:
                        st.error(str(e))

    rows = run("SELECT * FROM reports ORDER BY id DESC")
    everywhere = ("All", "NONE", "")
    if role == "Staff":
        rows = [r for r in rows if r["owner"] == uid]
    elif role == "Leader" and region not in everywhere:
        rows = [r for r in rows if r["region"] == region or r["region"] in everywhere]
    elif role == "Director":
        rows = [r for r in rows if r["status"] in ("Approved", "Returned", "Final")]

    todo = {"Staff": "Rejected", "Leader": "Pending", "Director": "Approved"}.get(role)
    if role == "Leader":
        count = sum(r["status"] in ("Pending", "Returned") for r in rows)
    else:
        count = sum(r["status"] == todo for r in rows)
    if count:
        st.sidebar.warning(f"📨 {count} báo cáo chờ bạn xử lý (tab Phê duyệt)")

    if not rows:
        st.info("Chưa có báo cáo nào.")
    else:
        table = pd.DataFrame(rows)[["id", "owner", "region", "title", "status", "note", "updated"]]
        table["status"] = table["status"].map(BADGE)
        st.dataframe(table, hide_index=True, use_container_width=True)

    for r in rows:
        k, status = r["id"], r["status"]
        mine = (role == "Staff" and status == "Rejected") or (role == "Leader" and status in ("Pending", "Returned")) \
            or (role == "Director" and status == "Approved")
        with st.expander(f"#{k} {r['title']} · {BADGE[status]}", expanded=mine):
            st.write(r["content"])
            if r["note"]:
                st.info(f"Ghi chú gần nhất: {r['note']}")
            data = pd.read_csv(io.StringIO(r["data"])) if r["data"] else None

            def update(new_status, note, content, csv_text):
                run("UPDATE reports SET status=?,note=?,content=?,data=?,updated=? WHERE id=? AND status=?",
                    (new_status, note, content, csv_text, now(), k, status))
                st.rerun()

            if mine and role == "Staff":
                content = st.text_area("Chỉnh sửa nội dung", r["content"], key=f"c{k}")
                up = st.file_uploader("Thay dữ liệu đính kèm", type="csv", key=f"u{k}")
                if st.button("🔁 Gửi duyệt lại", key=f"s{k}"):
                    try:
                        update("Pending", "", content, check_upload(up) or r["data"])
                    except ValueError as e:
                        st.error(str(e))
            elif mine and role == "Leader" and status == "Pending":
                edited = st.data_editor(data, key=f"d{k}") if data is not None else None
                note = st.text_input("Ghi chú (bắt buộc khi từ chối)", key=f"n{k}")
                a, b = st.columns(2)
                if a.button("✅ Duyệt & chuyển Manager", key=f"a{k}"):
                    csv_text = edited.to_csv(index=False) if edited is not None else ""
                    if csv_text:
                        commit_data(csv_text, enrich, save, path)
                    update("Approved", note, r["content"], csv_text)
                if b.button("🚫 Từ chối, trả về Staff", key=f"r{k}"):
                    if note.strip():
                        update("Rejected", note, r["content"], r["data"])
                    st.warning("Vui lòng ghi lý do.")
            elif mine and role == "Leader":
                content = st.text_area("Chỉnh sửa nội dung", r["content"], key=f"c{k}")
                if st.button("🔁 Gửi lại Manager", key=f"s{k}"):
                    update("Approved", "", content, r["data"])
            else:
                if data is not None:
                    st.dataframe(data, hide_index=True)
                if mine and role == "Director":
                    note = st.text_input("Ghi chú (bắt buộc khi từ chối)", key=f"n{k}")
                    a, b = st.columns(2)
                    if a.button("✅ Duyệt", key=f"a{k}"):
                        update("Final", note, r["content"], r["data"])
                    if b.button("🚫 Từ chối, trả về Leader", key=f"r{k}"):
                        if note.strip():
                            update("Returned", note, r["content"], r["data"])
                        st.warning("Vui lòng ghi lý do.")

    if role != "Staff" and rows:
        export_buttons(table, "Bao_cao_phe_duyet", user)
    if role == "Leader" and st.checkbox("Xuất dữ liệu giao dịch đang lọc"):
        if len(df_view) > 50000:
            st.warning("Hãy lọc còn tối đa 50.000 dòng rồi xuất.")
        else:
            export_buttons(df_view, "Du_lieu_dang_loc", user)

# MÔ HÌNH & CHÍNH SÁCH
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import LinearRegression

GB, LR = "Gradient Boosting", "Linear Regression"

def features(idx, start):
    t = (idx.year - start.year) * 12 + idx.month - start.month
    X = pd.DataFrame({"t": t}, index=idx)
    for m in range(2, 13):
        X[f"m{m}"] = (idx.month == m).astype(int)
    return X

def model(name):
    if name == LR:
        return LinearRegression()
    return GradientBoostingRegressor(n_estimators=200, learning_rate=0.05, max_depth=2, random_state=42)

def fit_predict(name, y, idx):
    return model(name).fit(features(y.index, y.index[0]), y).predict(features(idx, y.index[0]))

@st.cache_data
def evaluate(y):
    train, test = y[:-12], y[-12:]
    out = []
    for name in (GB, LR):
        p = fit_predict(name, train, test.index)
        err = test.values - p
        out.append({"Mô hình": name,
                    "R²": 1 - (err**2).sum() / ((test - test.mean())**2).sum(),
                    "MAE": np.abs(err).mean(), "RMSE": np.sqrt((err**2).mean()),
                    "MAPE (%)": np.mean(np.abs(err / test.values)) * 100})
    return pd.DataFrame(out)

def render_policy(user, df_all, df_view):
    if not is_section_unlocked(user["role"], "policy_12m"):
        render_locked_block("Hàm số quản trị, So sánh Mô hình & Chính sách 12 tháng", user["role"], "bị khóa với vai trò Staff")
        return
    st.subheader("📅 Biến động doanh thu theo tuần (theo bộ lọc)")
    if not df_view.empty:
        iso = df_view["order_date"].dt.isocalendar()
        key = iso.year.astype(str) + "-W" + iso.week.astype(str).str.zfill(2)
        wk = df_view.groupby(key)["net_revenue"].sum().rename_axis("Tuần").reset_index()
        wk["% so tuần liền trước"] = wk["net_revenue"].pct_change() * 100
        st.plotly_chart(px.line(wk, x="Tuần", y="net_revenue", markers=True), use_container_width=True)
        st.dataframe(wk, hide_index=True, use_container_width=True)

    daily = df_all.groupby(df_all["order_date"].dt.normalize())["net_revenue"].sum().asfreq("D", fill_value=0)
    y = daily.resample("MS").sum()
    if not daily.index[-1].is_month_end:
        y = y[:-1]  # bỏ tháng chưa trọn
    if len(y) < 36 or (y <= 0).any():
        st.warning("Cần ít nhất 36 tháng liên tục có doanh thu để đánh giá mô hình.")
        return

    st.subheader("🤖 So sánh mô hình (kiểm tra trên 12 tháng cuối)")
    res = evaluate(y)
    best = res.loc[res["RMSE"].idxmin()]
    other = res[res["Mô hình"] != best["Mô hình"]].iloc[0]
    res["Nhận xét"] = np.where(res["Mô hình"] == best["Mô hình"], "✅ Được chọn (RMSE thấp nhất)", "Đối chứng")
    st.dataframe(res.round(3), hide_index=True, use_container_width=True)
    st.success(f"**Chọn {best['Mô hình']}**: RMSE {best['RMSE']:,.0f} so với {other['RMSE']:,.0f}, "
               f"MAPE {best['MAPE (%)']:.2f}% so với {other['MAPE (%)']:.2f}%, "
               f"R² {best['R²']:.3f} so với {other['R²']:.3f}.")

    st.markdown("**Hồi quy tuyến tính: yếu tố tác động** (mức đổi doanh thu khi yếu tố tăng 1 độ lệch chuẩn)")
    drv = df_all.groupby(df_all["order_date"].dt.to_period("M").dt.to_timestamp()).agg(
        orders=("order_id", "nunique"), quantity=("quantity", "sum"), discount=("discount_amount", "sum"),
        price=("unit_price", "mean")).reindex(y.index)
    z = ((drv - drv.mean()) / drv.std().replace(0, 1)).fillna(0)
    coef = pd.DataFrame({"Yếu tố": ["Số đơn", "Sản lượng", "Giảm giá", "Đơn giá TB"],
                         "Hệ số": LinearRegression().fit(z, y).coef_})
    st.plotly_chart(px.bar(coef, x="Yếu tố", y="Hệ số"), use_container_width=True)

    name, rmse = best["Mô hình"], best["RMSE"]
    future = pd.date_range(y.index[-1] + pd.offsets.MonthBegin(), periods=12, freq="MS")
    fc = pd.DataFrame({"Tháng": future.strftime("%Y-%m"), "P_t": fit_predict(name, y, future).clip(min=0)})

    st.subheader("🏛️ Hàm số quản trị & Đề xuất chính sách (12 tháng tới)")
    left, right = st.columns(2)
    with left:
        g = st.slider("Mục tiêu tăng trưởng g (%)", 0, 30, 5) / 100
        budget = st.number_input("Tổng ngân sách Marketing & KM", 0.0, value=float(round(fc.P_t.sum() * 0.05)))
        rate = st.slider("Tỷ lệ thưởng vượt mục tiêu (%)", 0, 20, 5) / 100
        st.latex(r"P_{target}=P_t(1+g),\quad Ngưỡng=P_t-RMSE")
        st.latex(r"B_t=B\cdot\frac{P_t}{\sum P_t},\quad Thưởng=r\cdot\max(0,\ DT_t-P_{target})")
        fc["P_target"] = fc.P_t * (1 + g)
        fc["Ngưỡng cảnh báo"] = (fc.P_t - rmse).clip(lower=0)
        fc["Ngân sách"] = budget * fc.P_t / fc.P_t.sum() if fc.P_t.sum() else 0
    ratio = fc.P_t / fc.P_t.mean()
    fc["Mùa"] = np.select([ratio > 1.05, ratio < 0.95], ["Cao điểm", "Thấp điểm"], "Bình thường")
    with right:
        growth = (fc.P_t.sum() / y[-12:].sum() - 1) * 100
        st.markdown(f"**KPI & lương thưởng.** Dự báo 12 tháng thay đổi **{growth:+.1f}%**. "
                    f"Giao KPI tháng theo P_t, {'nâng' if growth > 0 else 'giữ thận trọng'} mức thách thức; "
                    f"thưởng {rate:.0%} phần doanh thu vượt P_target.")
        for season, plan in [("Cao điểm", "Tuyển thời vụ, bố trí tăng ca, nâng tồn kho dự phòng."),
                             ("Thấp điểm", "Đào tạo nội bộ, chăm sóc khách cũ, tối ưu chi phí.")]:
            months = ", ".join(fc.loc[fc["Mùa"] == season, "Tháng"]) or "không có"
            st.markdown(f"**{season}** ({months}): {plan}")
    st.dataframe(fc.round(0), hide_index=True, use_container_width=True)
    export_buttons(fc.round(0), "Ke_hoach_12_thang", user)

    st.subheader("🚨 Weekly Review")
    weekly = daily.resample("W-SUN").sum()
    weekly = weekly[weekly.index <= daily.index[-1]][-2:]
    hist = y[y.index < (weekly.index[0] - pd.Timedelta(days=6)).replace(day=1)]
    months = pd.DatetimeIndex([d.replace(day=1) for d in weekly.index])
    expected = fit_predict(name, hist, months) * 7 / months.days_in_month
    floor = expected - rmse * 7 / 30.4
    st.dataframe(pd.DataFrame({"Tuần kết thúc": weekly.index.date, "Thực tế": weekly.values,
                               "Ngưỡng": floor}).round(0), hide_index=True)
    if (weekly.values < floor).all():
        st.error("2 tuần liên tiếp dưới ngưỡng: đề xuất kích hoạt gói khuyến mãi ngắn hạn.")
    else:
        st.success("Chưa kích hoạt cảnh báo.")
    st.caption("Ngưỡng tuần được quy đổi từ dự báo tháng và RMSE theo số ngày.")

# ==============================================================================
# KHỞI CHẠY
# ==============================================================================
init_session_state()
if not st.session_state.authenticated:
    render_login_screen()
else:
    render_dashboard()
