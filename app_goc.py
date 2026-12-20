"""DragonWear - Sales Analytics (Streamlit).

Chạy:  streamlit run app.py
Cần có file SALE_DATA_CLEAN.xlsx nằm cùng thư mục với app.py.
"""
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# ----------------------------------------------------------------------------
# Cấu hình chung
# ----------------------------------------------------------------------------
FILE = Path(__file__).with_name("SALE_DATA_CLEAN.xlsx")
RED_D, ROSE, GREY = "#6b1f2e", "#8c4a57", "#bdbdbd"
ALL = "Tất cả"

CSS = """<style>.stApp{background:#f6f4f4}.block-container{padding-top:2.5rem}
[data-testid="stSidebar"]{background:#6b1f2e}[data-testid="stSidebar"] *{color:#fff!important}
[data-testid="stMetric"],[data-testid="stVerticalBlockBorderWrapper"]{background:#fff;border-radius:8px}
[data-testid="stMetricValue"]{font-size:1.5rem}</style>"""

KPI_NAMES = ["Doanh thu thuần", "Tổng đơn hàng", "Sản phẩm bán ra", "Lợi nhuận gộp",
             "Biên lợi nhuận gộp", "Giá trị đơn TB", "Tỷ lệ giảm giá", "Tỷ lệ hoàn trả (SP)"]
PCT_KPIS = (4, 6, 7)  # các chỉ số hiển thị dạng %


# ----------------------------------------------------------------------------
# Đọc và chuẩn bị dữ liệu
# ----------------------------------------------------------------------------
@st.cache_data(show_spinner="Đang đọc dữ liệu (khoảng 1 phút)...")
def load(path, mtime):  # mtime đổi (Excel được lưu lại) thì tự đọc lại
    sheets = pd.read_excel(path, sheet_name=["orders_clean", "order_item_clean", "products_clean",
                                             "geogarphy_clean", "promotion_clean", "returns_cleans"])
    o, i, p, g, pr, r = sheets.values()
    o = o.drop_duplicates("order_id").copy()
    # Toàn bộ order_date trong file đều dạng tháng/ngày/năm
    o["date"] = pd.to_datetime(o.order_date, format="%m/%d/%Y", errors="coerce")
    m = (i.merge(p.drop_duplicates("product_id")[["product_id", "product_name", "category", "unit_cogs"]], on="product_id")
           .merge(o.dropna(subset=["date"])[["order_id", "date", "zip", "channel_group"]], on="order_id")
           .merge(g.drop_duplicates("zip")[["zip", "vung_mien"]], on="zip", how="left")
           .merge(pr.drop_duplicates("promo_id")[["promo_id", "loai_khuyen_mai"]], on="promo_id", how="left"))
    m = m.fillna({"vung_mien": "Chưa rõ", "loai_khuyen_mai": "Chưa rõ", "channel_group": "Chưa rõ"})
    m["rev"] = m.quantity * m.unit_price - m.discount_amount
    m["gp"] = m.rev - m.quantity * m.unit_cogs
    q = r.groupby(["order_id", "product_id"])[["return_quantity", "refund_amount"]].sum()
    m = m.join(q, on=["order_id", "product_id"])
    # Nếu một (đơn, sản phẩm) xuất hiện nhiều dòng thì chỉ tính hoàn trả một lần
    m.loc[m.duplicated(["order_id", "product_id"]), ["return_quantity", "refund_amount"]] = 0
    m = m.fillna({"return_quantity": 0, "refund_amount": 0})
    m["year"], m["month"], m["quarter"] = m.date.dt.year, m.date.dt.month, m.date.dt.quarter
    reasons = r[["order_id", "product_id", "ly_do_tra_hang", "refund_amount"]]
    return m, reasons


# ----------------------------------------------------------------------------
# Tiện ích
# ----------------------------------------------------------------------------
def safe_div(a, b):
    return a / b if b else 0.0


def where(x, col, v):
    return x if v == ALL else x[x[col] == v]


def pick(box, label, values):
    return box.selectbox(label, [ALL] + sorted(values))


def show(title, fig, box=st, h=300):
    """Vẽ biểu đồ plotly trong một khung có tiêu đề."""
    with box.container(border=True):
        st.markdown(f"**{title}**")
        fig.update_layout(height=h, margin=dict(l=5, r=5, t=20, b=5), showlegend=False,
                          paper_bgcolor="white", plot_bgcolor="white")
        st.plotly_chart(fig)


def kpi(x):
    rev, gp, n, disc = x.rev.sum(), x.gp.sum(), x.order_id.nunique(), x.discount_amount.sum()
    qty = x.quantity.sum()
    return [rev, n, qty, gp, safe_div(gp, rev) * 100, safe_div(rev, n),
            safe_div(disc, rev + disc) * 100, safe_div(x.return_quantity.sum(), qty) * 100]


def render_metric(box, k, now, prev):
    v = now[k]
    pct = k in PCT_KPIS
    if prev is None:
        delta = None
    elif pct:
        delta = f"{v - prev[k]:+.2f} điểm %"
    else:
        delta = f"{(safe_div(v, prev[k]) - 1) * 100:+.1f}% vs PY" if prev[k] else None
    box.metric(KPI_NAMES[k], f"{v:.2f}%" if pct else f"{v:,.0f}", delta,
               delta_color="inverse" if k >= 6 else "normal")


# ----------------------------------------------------------------------------
# Bộ lọc
# ----------------------------------------------------------------------------
def render_filters(m):
    """Trả về (b, t, d, year):
       b = đã lọc Danh mục/Vùng/Kênh/Khuyến mãi
       t = b + lọc Quý/Tháng (dùng để so sánh cùng kỳ năm trước)
       d = t + lọc Năm
    """
    cat_sel = st.radio("Danh mục", [ALL] + sorted(m.category.unique().tolist()), horizontal=True)
    c = st.columns(6)
    year = pick(c[0], "Năm", m.year.unique().tolist())
    quarter = pick(c[1], "Quý", [1, 2, 3, 4])
    month = pick(c[2], "Tháng (kỳ)", list(range(1, 13)))
    region = pick(c[3], "Vùng", m.vung_mien.unique().tolist())
    channel = pick(c[4], "Kênh", m.channel_group.unique().tolist())
    promo = pick(c[5], "Khuyến mãi", m.loai_khuyen_mai.unique().tolist())

    b = m
    for col, v in [("category", cat_sel), ("vung_mien", region),
                   ("channel_group", channel), ("loai_khuyen_mai", promo)]:
        b = where(b, col, v)
    t = where(where(b, "quarter", quarter), "month", month)
    d = where(t, "year", year)
    return b, t, d, year


# ----------------------------------------------------------------------------
# Trang Dự báo
# ----------------------------------------------------------------------------
def forecast(s):
    l12 = s.iloc[-12:].sum()
    base = s.iloc[-48:-36].sum()
    gr = (l12 / base) ** (1 / 3) - 1 if len(s) >= 48 and base > 0 else 0
    hist = s.iloc[-36:]
    season = hist.groupby(hist.index.month).mean()
    season /= season.sum()
    idx = [s.index[-1] + k for k in range(1, 13)]
    return pd.Series([l12 * (1 + gr) * season[x.month] for x in idx], index=idx)


def page_forecast(m, b, last):
    end = last.to_period("M") - (0 if last.is_month_end else 1)
    s = b.groupby(b.date.dt.to_period("M")).rev.sum().reindex(
        pd.period_range(m.date.min(), end, freq="M"), fill_value=0)
    if len(s) < 24 or s.sum() <= 0:
        st.warning("Không đủ dữ liệu để dự báo")
        st.stop()

    fc = forecast(s)
    err = None
    if len(s) >= 36:
        act = s.iloc[-12:]
        err = ((forecast(s.iloc[:-12]) - act).abs() / act.where(act > 0)).mean()

    a, e, f = st.columns(3)
    a.metric("Dự báo tháng tới", f"{fc.iloc[0]:,.0f}")
    e.metric("Dự báo 12 tháng tới", f"{fc.sum():,.0f}", f"{(fc.sum() / s.iloc[-12:].sum() - 1) * 100:+.1f}%")
    f.metric("Sai số kiểm định TB/tháng", "—" if err is None else f"{err * 100:.1f}%")

    recent = s.iloc[-24:]
    fig = go.Figure([
        go.Bar(x=recent.index.astype(str), y=recent.values, marker_color=RED_D),
        go.Bar(x=fc.index.astype(str), y=fc.values,
               marker=dict(color="white", line=dict(color=RED_D, width=1),
                           pattern=dict(shape="/", fgcolor=RED_D))),
    ])
    show("Thực tế (đặc) và dự báo (gạch chéo)", fig, h=420)
    st.caption("Mức 12 tháng gần nhất × tăng trưởng bình quân 3 năm × mùa vụ 3 năm. "
               "Không phụ thuộc bộ lọc Năm, Quý, Tháng.")


# ----------------------------------------------------------------------------
# Trang Tổng quan
# ----------------------------------------------------------------------------
def page_overview(t, d, year, last, reasons):
    if d.empty:
        st.warning("Không có dữ liệu cho bộ lọc này")
        st.stop()

    now, prev = kpi(d), None
    if year != ALL:
        py = t[t.year == year - 1]
        if year == last.year:
            py = py[py.date <= last - pd.DateOffset(years=1)]
        if len(py):
            prev = kpi(py)

    # Hàng KPI
    for k, box in enumerate(st.columns(5), start=3):
        render_metric(box, k, now, prev)

    left, mid, right = st.columns([5, 3, 3])

    # 3 biểu đồ donut: tỷ trọng khuyến mãi
    km = d.promo_id.astype(str).str.startswith("PROMO")
    parts = [(d.rev[km].sum(), d.rev[~km].sum()),
             (d.order_id[km].nunique(), now[1] - d.order_id[km].nunique()),
             (d.quantity[km].sum(), d.quantity[~km].sum())]
    for k, (box, (yes, no)) in enumerate(zip(left.columns(3), parts)):
        with box.container(border=True):
            render_metric(st, k, now, prev)
            st.caption("Tỷ trọng khuyến mãi")
            f = go.Figure(go.Pie(labels=["Có", "Không"], values=[yes, no], hole=.7, sort=False,
                                 textinfo="label+percent", textposition="outside",
                                 marker_colors=[RED_D, GREY]))
            f.update_layout(height=190, showlegend=False, margin=dict(l=30, r=30, t=25, b=25))
            st.plotly_chart(f)

    # Doanh thu theo khoảng giá
    band = pd.cut(d.unit_price, [0, 1000, 3000, 5000, 10000, float("inf")],
                  labels=["<1K", "1-3K", "3-5K", "5-10K", ">10K"])
    pb = d.groupby(band, observed=False).rev.sum()
    show("Doanh thu theo khoảng giá",
         go.Figure(go.Bar(x=pb.index.astype(str), y=pb.values, texttemplate="%{y:.3s}",
                          marker_color=[RED_D if v == pb.max() else GREY for v in pb])), mid)

    # Doanh thu theo kênh
    rg = d.groupby("channel_group").rev.sum().sort_values()
    show("Doanh thu theo kênh",
         go.Figure(go.Bar(x=rg.values, y=rg.index, orientation="h", texttemplate="%{x:.3s}",
                          marker_color=[GREY] * max(len(rg) - 2, 0) + [ROSE, RED_D][-len(rg):])), right)

    # Doanh thu theo tháng + bảng chi tiết
    left, right = st.columns([6, 5])
    ms = d.groupby(d.date.dt.to_period("M")).rev.sum()
    fig = go.Figure(go.Scatter(x=ms.index.astype(str), y=ms.values, fill="tozeroy",
                               mode="lines+markers", line_color=RED_D))
    fig.update_xaxes(type="category")  # tránh plotly hiểu nhầm "2017-02" là mốc thời gian
    show("Doanh thu theo tháng", fig, left, h=380)

    with right.container(border=True):
        st.markdown("**Chi tiết theo danh mục và vùng**")
        g = d.groupby(["category", "vung_mien"]).agg(
            Đơn=("order_id", "nunique"), SP=("quantity", "sum"),
            DT=("rev", "sum"), LN=("gp", "sum"))
        g["Biên %"] = g.LN / g.DT * 100
        g.index.names = ["Danh mục", "Vùng"]
        g = g.rename(columns={"DT": "Doanh thu", "LN": "LN gộp"})
        # st.table thay cho st.dataframe: không cần tải thêm file JS lười (DataFrame.*.js)
        # nên không bị lỗi "Failed to fetch dynamically imported module" trên Codespaces.
        shown = g.copy()
        for col in ["Đơn", "SP", "Doanh thu", "LN gộp"]:
            shown[col] = shown[col].map("{:,.0f}".format)
        shown["Biên %"] = shown["Biên %"].map("{:.1f}".format)
        st.table(shown)

    # Lợi nhuận theo khuyến mãi + Top sản phẩm
    left, right = st.columns(2)
    lg = d.groupby("loai_khuyen_mai").gp.sum().sort_values()
    show("Lợi nhuận gộp theo loại khuyến mãi",
         go.Figure(go.Bar(x=lg.values, y=lg.index, orientation="h", texttemplate="%{x:.3s}",
                          marker_color=["#c62828" if v < 0 else RED_D for v in lg])), left)
    top = d.groupby("product_name").rev.sum().nlargest(10)
    show("Top 10 sản phẩm", go.Figure(go.Bar(x=top.index, y=top.values, marker_color=RED_D)), right)

    # Tiền hoàn theo lý do trả hàng
    rt = d[d.return_quantity > 0][["order_id", "product_id"]].drop_duplicates().merge(
        reasons, on=["order_id", "product_id"])
    if len(rt):
        x = rt.groupby("ly_do_tra_hang").refund_amount.sum().sort_values()
        show("Tiền hoàn theo lý do trả hàng",
             go.Figure(go.Bar(x=x.values, y=x.index, orientation="h", texttemplate="%{x:.3s}",
                              marker_color=ROSE)))


# ----------------------------------------------------------------------------
# Điểm vào chương trình
# ----------------------------------------------------------------------------
def main():
    st.set_page_config(page_title="DragonWear - Sales Analytics", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)

    if not FILE.exists():
        st.error(f"Không tìm thấy file dữ liệu: {FILE}")
        st.stop()
    m, reasons = load(str(FILE), FILE.stat().st_mtime)
    last = m.date.max()

    st.sidebar.markdown("## DRAGONWEAR\nSALES ANALYTICS")
    page = st.sidebar.radio("Trang", ["🏠 Tổng quan", "📈 Dự báo"])

    b, t, d, year = render_filters(m)

    if page.endswith("Dự báo"):
        page_forecast(m, b, last)
    else:
        page_overview(t, d, year, last, reasons)


if __name__ == "__main__":
    main()
