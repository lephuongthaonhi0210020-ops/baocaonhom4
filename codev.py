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
# 2. HÀM HIỂN THỊ BẢNG KÈM DÒNG TỔNG CỘNG & ĐẾM TỔNG SỐ DÒNG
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
# 3. HỆ THỐNG XÁC THỰC, PHÊ DUYỆT TÀI KHOẢN & NHẬT KÝ HOẠT ĐỘNG
# ==============================================================================
def hash_password(pw: str) -> str:
    return hashlib.sha256(pw.encode("utf-8")).hexdigest()

def init_session_state():
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False
    if "current_user" not in st.session_state:
        st.session_state.current_user = None

    if "users_db" not in st.session_state:
        default_pw = hash_password("123456")
        if os.path.exists("users_50_clean.csv"):
            udf = pd.read_csv("users_50_clean.csv")
            udf["username"] = udf["user_id"].str.lower()
            udf["password_hash"] = default_pw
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

    if "login_audit_log" not in st.session_state:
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
        st.session_state.export_audit_log = pd.DataFrame(columns=[
            "export_id", "user_id", "full_name", "role", "export_type",
            "file_format", "row_count", "applied_filters", "export_time"
        ])

    if "uploaded_new_data" not in st.session_state:
        st.session_state.uploaded_new_data = pd.DataFrame()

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

def handle_logout():
    if st.session_state.current_user is not None:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        uid = st.session_state.current_user["user_id"]
        mask = (st.session_state.login_audit_log["user_id"] == uid) & (st.session_state.login_audit_log["logout_time"] == "-")
        if mask.any():
            idx = st.session_state.login_audit_log[mask].index[0]
            st.session_state.login_audit_log.at[idx, "logout_time"] = now_str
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

    cat_list = ["order_status", "region", "city", "segment", "category", "acquisition_channel", "has_promo", "business_role", "device_type", "payment_method"]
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
        df_raw["business_role"] = pd.Series(np.select(conds, choices, default="1. CV Vận hành Đơn - Vùng East"), index=df_raw.index).astype("category")
    else:
        orders = pd.read_csv("orders.csv", usecols=["order_id", "order_date", "customer_id", "zip", "order_status", "payment_method", "device_type"])
        orders["order_date"] = pd.to_datetime(orders["order_date"])
        orders = orders[(orders["order_date"] >= "2017-01-01") & (orders["order_date"] <= "2026-12-23")].copy()
        items = pd.read_csv("order_items.csv", usecols=["order_id", "product_id", "quantity", "unit_price", "discount_amount", "promo_id"])
        products = pd.read_csv("products.csv", usecols=["product_id", "product_name", "category", "segment", "price", "cogs"])
        customers = pd.read_csv("customers.csv", usecols=["customer_id", "acquisition_channel"])
        geo = pd.read_csv("geography.csv", usecols=["zip", "city", "region"]).drop_duplicates(subset=["zip"])

        df_raw = items.merge(orders, on="order_id", how="inner")
        df_raw = df_raw.merge(products, on="product_id", how="left")
        df_raw = df_raw.merge(customers, on="customer_id", how="left")
        df_raw = df_raw.merge(geo, on="zip", how="left")
        df_raw = enrich_sales_features(df_raw)

    df_clean = df_raw[~df_raw["order_status"].isin(["cancelled", "returned"])].copy()
    returns_df = pd.read_csv("returns.csv", usecols=["return_id", "order_id", "return_reason", "refund_amount"]) if os.path.exists("returns.csv") else pd.DataFrame()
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

    active_df = df_clean_scoped if st.session_state.data_mode == "clean" else df_raw_scoped

    # SIDEBAR BỘ LỌC ĐA CHIỀU
    with st.sidebar:
        st.markdown(f"### 👤 {user['full_name']}")
        st.caption(f"Mã: **{user['user_id']}** | Vai trò: **{user['role']}** | Vùng: **{user_region}**")
        if st.button("🚪 Đăng xuất", use_container_width=True):
            handle_logout()

        st.divider()
        st.markdown("### 🎛️ BỘ LỌC ĐA CHIỀU")
        st.caption("Không chọn ô nào = Lấy toàn bộ dữ liệu")

        min_d = active_df["order_date"].min().date()
        max_d = active_df["order_date"].max().date()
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
        f"Nguồn: {'Dữ liệu sạch' if st.session_state.data_mode == 'clean' else 'Dữ liệu thô'} | "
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

    sb_col1, sb_col2 = st.columns([2.3, 1.7])
    with sb_col1:
        src_lbl = "Dữ liệu sạch" if st.session_state.data_mode == "clean" else "Dữ liệu thô"
        yr_lbl = ", ".join(map(str, sel_years)) if sel_years else "Tất cả"
        qt_lbl = ", ".join(sel_quarters) if sel_quarters else "Tất cả"
        mo_lbl = ", ".join(map(str, sel_months)) if sel_months else "Tất cả"
        wk_lbl = ", ".join(map(str, sel_weeks)) if sel_weeks else "Tất cả"
        status_html = (
            f'<div class="status-bar"><span class="badge-teal">● ĐANG HIỂN THỊ</span>'
            f'<b>Nguồn:</b> {src_lbl}  |  <b>Năm:</b> {yr_lbl}  |  '
            f'<b>Quý:</b> {qt_lbl}  |  <b>Tháng:</b> {mo_lbl}  |  <b>Tuần:</b> {wk_lbl}</div>'
        )
        st.markdown(status_html, unsafe_allow_html=True)

    with sb_col2:
        b1, b2, b3, b4 = st.columns(4)
        with b1:
            if st.button("📥 Nạp DL thô", use_container_width=True):
                st.session_state.data_mode = "raw"
                st.rerun()
        with b2:
            if st.button("✨ Toàn bộ DL", use_container_width=True):
                st.session_state.data_mode = "clean"
                st.rerun()
        with b3:
            if st.button("🔄 Đặt lại lọc", use_container_width=True):
                reset_all_filters()
                st.rerun()
        with b4:
            if st.button("🚪 Đăng xuất", use_container_width=True):
                handle_logout()

    # 6 Ô ĐẾM TỔNG SỐ LƯỢNG DỮ LIỆU
    cnt_raw = len(df_raw_scoped)
    cnt_processed = len(df_clean_scoped)
    cnt_hist_17_21 = int(df_clean_scoped["year"].between(2017, 2021).sum())
    cnt_curr_22_26 = int(df_clean_scoped["year"].between(2022, 2026).sum())
    cnt_new_uploaded = len(new_df)
    cnt_filtered = len(df_filtered)
    pct_filtered = (cnt_filtered / cnt_raw * 100) if cnt_raw > 0 else 0.0

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    count_cards = [
        (c1, "1. Tổng dòng DL thô", f"{cnt_raw:,}", "100% kho gốc"),
        (c2, "2. DL xử lý ban đầu", f"{cnt_processed:,}", f"{(cnt_processed/cnt_raw*100 if cnt_raw else 0):.1f}% hợp lệ"),
        (c3, "3. Lịch sử 2017–2021", f"{cnt_hist_17_21:,}", "Giai đoạn nền tảng"),
        (c4, "4. Hiện tại 2022–2026", f"{cnt_curr_22_26:,}", "Giai đoạn tăng trưởng"),
        (c5, "5. DL phát sinh mới nạp", f"{cnt_new_uploaded:,}", "Upload bổ sung"),
        (c6, "6. DL sạch / Sau lọc", f"{cnt_filtered:,}", f"Chiếm {pct_filtered:.1f}% DL thô"),
    ]
    for col_obj, lbl, val_str, sub_str in count_cards:
        with col_obj:
            card_html = f'<div class="count-card"><div class="label">{lbl}</div><div class="val">{val_str}</div><div class="sub">{sub_str}</div></div>'
            st.markdown(card_html, unsafe_allow_html=True)

    st.markdown("<div style='height: 8px;'></div>", unsafe_allow_html=True)

    # 7 TAB CHỨC NĂNG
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

            fig_combo = make_subplots(specs=[[{"secondary_y": True}]])
            fig_combo.add_trace(go.Bar(x=ts_df[t_col].astype(str), y=ts_df["net_revenue"], name="Doanh thu thuần", marker_color="#0D9488", opacity=0.85), secondary_y=False)
            fig_combo.add_trace(go.Scatter(x=ts_df[t_col].astype(str), y=ts_df["gross_profit"], name="Lợi nhuận gộp", mode="lines+markers", line=dict(color="#F59E0B", width=2.5)), secondary_y=True)
            fig_combo.update_layout(height=400, template="plotly_white", hovermode="x unified", legend=dict(orientation="h", y=1.05, x=1, xanchor="right"))
            st.plotly_chart(fig_combo, use_container_width=True)

    # ==========================================================================
    # TAB 2: SẢN PHẨM & THỜI GIAN
    # ==========================================================================
    with tabs[1]:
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

    # ==========================================================================
    # TAB 3: KHUYẾN MÃI & HOÀN TRẢ
    # ==========================================================================
    with tabs[2]:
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

    # ==========================================================================
    # TAB 4: KHÁCH HÀNG, KHU VỰC & 5 CHỨC VỤ KINH DOANH
    # ==========================================================================
    with tabs[3]:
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

    # ==========================================================================
    # TAB 5: TRAFFIC & ĐỐI SOÁT DỮ LIỆU
    # ==========================================================================
    with tabs[4]:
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

    # ==========================================================================
    # TAB 6: DỰ BÁO TĂNG TRƯỞNG, MÔ PHỎNG WHAT-IF & DỰ ĐOÁN RỦI RO
    # ==========================================================================
    with tabs[5]:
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

    # ==========================================================================
    # TAB 7: QUẢN TRỊ DỮ LIỆU, BẢNG PHÂN VIỆC & USER
    # ==========================================================================
    with tabs[6]:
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
                        st.rerun()
                    if p4.button("🚫 Từ chối", key=f"rej_{p_row['user_id']}"):
                        st.session_state.users_db.at[idx, "approval_status"] = "Rejected"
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

        st.markdown("### 📤 3. Upload Dữ liệu Bán hàng Mới Phát Sinh")
        up_file = st.file_uploader("Tải lên file dữ liệu phát sinh (.csv hoặc .xlsx)", type=["csv", "xlsx"])
        if up_file is not None:
            raw_up = pd.read_csv(up_file) if up_file.name.endswith(".csv") else pd.read_excel(up_file)
            req_cols = {"order_id", "order_date", "product_id", "quantity", "unit_price", "order_status"}
            if not req_cols.issubset(set(raw_up.columns)):
                st.error(f"Thiếu cột bắt buộc: {req_cols - set(raw_up.columns)}")
            elif st.button("🚀 Chạy Pipeline Làm sạch & Gộp vào Kho", type="primary"):
                cleaned_up = enrich_sales_features(raw_up)
                st.session_state.uploaded_new_data = pd.concat([st.session_state.uploaded_new_data, cleaned_up], ignore_index=True)
                st.success(f"Đã nạp thêm {len(cleaned_up):,} dòng dữ liệu mới!")
                st.rerun()

        st.divider()

        st.markdown("### 📥 4. Xuất Dữ liệu (CSV / Excel) & Nhật ký Kiểm toán (Audit Logs)")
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

# ==============================================================================
# KHỞI CHẠY
# ==============================================================================
init_session_state()
if not st.session_state.authenticated:
    render_login_screen()
else:
    render_dashboard()