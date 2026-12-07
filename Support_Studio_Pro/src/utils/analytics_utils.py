import pandas as pd

try:
    import plotly.graph_objects as go
    import plotly.express as px
    HAS_PLOTLY = True
except ImportError:
    go = None
    px = None
    HAS_PLOTLY = False

PALETTE = ["#0D9488", "#0F1E33", "#2563EB", "#D97706", "#E11D48", "#64748B"]


def _base_layout(fig, title: str, height: int = 330):
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color="#0F172A", family="sans-serif"), x=0.01),
        height=height,
        margin=dict(l=16, r=16, t=44, b=24),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(color="#0F172A", size=12),
        legend=dict(orientation="h", yanchor="bottom", y=-0.22, xanchor="center", x=0.5),
    )
    return fig


def get_orders_by_status_df(orders_df: pd.DataFrame) -> pd.DataFrame:
    if orders_df.empty or "order_status" not in orders_df.columns:
        return pd.DataFrame(columns=["Status", "Orders"])
    counts = orders_df["order_status"].fillna("Unknown").value_counts().reset_index()
    counts.columns = ["Status", "Orders"]
    return counts


def get_category_revenue_df(orders_df: pd.DataFrame, products_df: pd.DataFrame) -> pd.DataFrame:
    if orders_df.empty or products_df.empty:
        return pd.DataFrame(columns=["Category", "Revenue", "Orders"])
    prod_cat = dict(zip(products_df["product_id"].astype(str), products_df["category"].astype(str)))
    rows = []
    for _, r in orders_df.iterrows():
        pids = [p.strip() for p in str(r.get("product_ids", "")).split(",") if p.strip()]
        total = float(r.get("order_total", 0) or 0)
        share = total / max(1, len(pids))
        for pid in pids:
            rows.append({"Category": prod_cat.get(pid, "Other"), "Revenue": share, "Orders": 1})
    if not rows:
        return pd.DataFrame(columns=["Category", "Revenue", "Orders"])
    agg = pd.DataFrame(rows).groupby("Category", as_index=False).agg({"Revenue": "sum", "Orders": "sum"})
    return agg.sort_values("Revenue", ascending=False).reset_index(drop=True)


def get_tickets_by_status_df(tickets_df: pd.DataFrame) -> pd.DataFrame:
    order = ["OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED"]
    counts = {s: 0 for s in order}
    if not tickets_df.empty and "resolution_status" in tickets_df.columns:
        vc = tickets_df["resolution_status"].astype(str).str.upper().value_counts()
        for k, v in vc.items():
            if k in counts:
                counts[k] = int(v)
    return pd.DataFrame({
        "Status": [s.replace("_", " ").title() for s in order],
        "RawStatus": order,
        "Tickets": [counts[s] for s in order],
    })


def get_faq_coverage_df(faqs_df: pd.DataFrame) -> pd.DataFrame:
    if faqs_df.empty or "category" not in faqs_df.columns:
        return pd.DataFrame(columns=["Category", "Articles"])
    vc = faqs_df["category"].fillna("General").value_counts().reset_index()
    vc.columns = ["Category", "Articles"]
    return vc


def build_orders_by_status_chart(orders_df: pd.DataFrame):
    counts = get_orders_by_status_df(orders_df)
    if not HAS_PLOTLY:
        return counts
    if counts.empty:
        return _base_layout(go.Figure(), "Orders by Status (No Data)")
    fig = px.pie(counts, names="Status", values="Orders", hole=0.56, color_discrete_sequence=PALETTE)
    fig.update_traces(textposition="inside", textinfo="percent+label")
    return _base_layout(fig, "Orders by Status")


def build_category_revenue_chart(orders_df: pd.DataFrame, products_df: pd.DataFrame):
    agg = get_category_revenue_df(orders_df, products_df)
    if not HAS_PLOTLY:
        return agg
    if agg.empty:
        return _base_layout(go.Figure(), "Category Revenue & Order Volume (No Data)")
    fig = go.Figure()
    fig.add_trace(go.Bar(x=agg["Category"], y=agg["Revenue"], name="Revenue (₹)", marker_color="#0D9488", yaxis="y"))
    fig.add_trace(go.Scatter(
        x=agg["Category"], y=agg["Orders"], name="Items Ordered",
        mode="lines+markers", marker=dict(color="#0F1E33", size=8), line=dict(color="#0F1E33", width=2.5), yaxis="y2",
    ))
    fig.update_layout(
        yaxis=dict(title="Revenue (₹)", gridcolor="#E2E8F0"),
        yaxis2=dict(title="Items Ordered", overlaying="y", side="right", showgrid=False),
        xaxis=dict(title=""),
    )
    return _base_layout(fig, "Revenue & Demand by Product Category")


def build_tickets_by_status_chart(tickets_df: pd.DataFrame):
    df_status = get_tickets_by_status_df(tickets_df)
    if not HAS_PLOTLY:
        return df_status
    colors = {"OPEN": "#D97706", "IN_PROGRESS": "#2563EB", "RESOLVED": "#0D9488", "CLOSED": "#475569"}
    fig = go.Figure(go.Bar(
        x=df_status["Status"],
        y=df_status["Tickets"],
        marker_color=[colors[s] for s in df_status["RawStatus"]],
        text=df_status["Tickets"],
        textposition="outside",
    ))
    fig.update_layout(yaxis=dict(title="Tickets", gridcolor="#E2E8F0"))
    return _base_layout(fig, "Escalation Lifecycle Distribution", height=310)


def build_faq_coverage_chart(faqs_df: pd.DataFrame):
    vc = get_faq_coverage_df(faqs_df)
    if not HAS_PLOTLY:
        return vc
    if vc.empty:
        return _base_layout(go.Figure(), "FAQ Knowledge Coverage (No Data)", height=310)
    fig = go.Figure(go.Bar(
        y=vc["Category"], x=vc["Articles"], orientation="h",
        marker_color="#0F1E33", text=vc["Articles"], textposition="outside",
    ))
    fig.update_layout(xaxis=dict(title="FAQ Articles", gridcolor="#E2E8F0"))
    return _base_layout(fig, "FAQ Knowledge Coverage by Category", height=310)
