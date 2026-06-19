import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import json
import requests

st.set_page_config(
    page_title="Metro Brands · Sales Performance",
    page_icon=":material/storefront:",
    layout="wide",
)

COLORS = {
    "gold": "#E0B257",
    "clay": "#D17449",
    "teal": "#62ABA0",
    "sage": "#92BC6E",
    "rose": "#D45B43",
    "muted": "#A8967B",
    "faint": "#7A6A57",
    "panel": "#1F1810",
    "ink": "#16100A",
    "ivory": "#F3ECDF",
}

TYPE_COLORS = ["#E0B257", "#62ABA0", "#D17449", "#92BC6E", "#B98FC9", "#6E9BD1", "#D98AA6", "#8C7A5E", "#5FB0A0"]

BRAND_MAPPING = {
    "Metro": "Core1",
    "Mochi": "Core2",
    "Crocs": "MP",
    "Market Place": "MP",
    "Market Place Sports": "MP Sports",
    "Fila": "Sports1",
    "FitFlop": "Strategic1",
    "Foot Locker": "Strategic2",
    "Metro Active": "Sports2",
    "New Era": "Value1",
    "Walkway": "Value2",
    "Shoe Depot": "Other1",
}


@st.cache_data(ttl=600)
def load_data():
    conn = st.connection("snowflake")

    sales_df = conn.query("""
        SELECT
            STORE_TYPE AS BRAND,
            STORE_CODE,
            DATE_TRUNC('MONTH', SALE_DATE)::DATE AS MONTH,
            SALES_TYPE,
            SUM(AMOUNT)::FLOAT AS NET_SALES
        FROM METRO_BRANDS_DEMO.PUBLIC.SALES
        WHERE SALE_DATE >= '2026-01-01' AND SALE_DATE <= '2026-06-16'
        GROUP BY 1, 2, 3, 4
    """)

    quota_df = conn.query("""
        SELECT
            BRAND,
            STORE_CODE,
            DATE_TRUNC('MONTH', QUOTA_DATE)::DATE AS MONTH,
            SUM(QUOTA_PER_DAY)::FLOAT AS QUOTA
        FROM METRO_BRANDS_DEMO.PUBLIC.QUOTA
        WHERE QUOTA_DATE >= '2026-01-01' AND QUOTA_DATE <= '2026-06-16'
        GROUP BY 1, 2, 3
    """)

    budget_df = conn.query("""
        SELECT
            BRAND,
            DATE_TRUNC('MONTH', BUDGET_DATE)::DATE AS MONTH,
            SUM(BUDGET_PER_DAY * 100000)::FLOAT AS BUDGET
        FROM METRO_BRANDS_DEMO.PUBLIC.BUDGET
        WHERE BUDGET_DATE >= '2026-01-01' AND BUDGET_DATE <= '2026-06-16'
        GROUP BY 1, 2
    """)

    return sales_df, quota_df, budget_df


def normalize_brand(brand):
    if brand is None:
        return None
    b = brand.strip().title()
    mapping = {
        "Fitflop": "FitFlop",
        "Foot Locker": "Foot Locker",
        "Nykaa Foot Locker": "Foot Locker",
        "Naykaa Foot Locker": "Foot Locker",
        "Metro Mochi Outlet": "Mochi",
        "Biofoot": "BioFoot",
    }
    return mapping.get(b, b)


sales_df, quota_df, budget_df = load_data()

sales_df["BRAND"] = sales_df["BRAND"].apply(normalize_brand)
quota_df["BRAND"] = quota_df["BRAND"].apply(normalize_brand)
budget_df["BRAND"] = budget_df["BRAND"].apply(normalize_brand)

all_months = sorted(sales_df["MONTH"].unique())
all_brands = sorted(sales_df["BRAND"].dropna().unique())

MONTH_LABELS = {
    pd.Timestamp("2026-01-01"): "Jan",
    pd.Timestamp("2026-02-01"): "Feb",
    pd.Timestamp("2026-03-01"): "Mar",
    pd.Timestamp("2026-04-01"): "Apr",
    pd.Timestamp("2026-05-01"): "May",
    pd.Timestamp("2026-06-01"): "Jun",
}

st.markdown(
    "<span style='font-size:11px;letter-spacing:0.28em;text-transform:uppercase;color:#E0B257;font-weight:600;'>"
    "Metro Brands Limited · Premium Footwear Retail</span>",
    unsafe_allow_html=True,
)
st.title("Sales Performance Cockpit")
st.caption("Format & store sales vs. budget and quota · FY2026 year-to-date")

col_period, col_format = st.columns([1, 1])
with col_period:
    period_options = ["Jan – Jun (YTD)"] + [MONTH_LABELS.get(m, str(m)) + " 2026" for m in all_months]
    period = st.selectbox("Period", period_options, label_visibility="collapsed")
with col_format:
    format_options = ["All brands"] + all_brands
    brand_filter = st.selectbox("Brand", format_options, label_visibility="collapsed")

if period == "Jan – Jun (YTD)":
    selected_months = all_months
else:
    idx = period_options.index(period) - 1
    selected_months = [all_months[idx]]

fs = sales_df[sales_df["MONTH"].isin(selected_months)]
fq = quota_df[quota_df["MONTH"].isin(selected_months)]
fb = budget_df[budget_df["MONTH"].isin(selected_months)]

if brand_filter != "All brands":
    fs = fs[fs["BRAND"] == brand_filter]
    fq = fq[fq["BRAND"] == brand_filter]
    fb = fb[fb["BRAND"] == brand_filter]

total_sales = float(fs["NET_SALES"].sum())
total_quota = float(fq["QUOTA"].sum())
total_budget = float(fb["BUDGET"].sum())

vs_budget = (total_sales / total_budget * 100) if total_budget > 0 else 0
vs_quota = (total_sales / total_quota * 100) if total_quota > 0 else 0
active_stores = fs[fs["NET_SALES"] > 0]["STORE_CODE"].nunique()
active_brands = fs[fs["NET_SALES"] > 0]["BRAND"].nunique()

def fmt_cr(val):
    cr = val / 1e7
    if cr >= 100:
        return f"{cr:.0f}"
    elif cr >= 10:
        return f"{cr:.1f}"
    return f"{cr:.2f}"


def delta_badge(pct):
    if pct >= 100:
        return f"+{pct - 100:.1f}% above"
    return f"-{100 - pct:.1f}% below"


k1, k2, k3, k4, k5 = st.columns(5)
with k1:
    st.metric(
        "Net sales",
        f"₹{fmt_cr(total_sales)} cr",
        delta=f"Net of returns · {'Jan–Jun YTD' if period == 'Jan – Jun (YTD)' else period}",
        delta_color="off",
    )
with k2:
    st.metric(
        "vs Budget",
        f"{vs_budget:.1f}%",
        delta=delta_badge(vs_budget),
        delta_color="normal" if vs_budget >= 100 else "inverse",
    )
with k3:
    st.metric(
        "vs Quota",
        f"{vs_quota:.1f}%",
        delta=delta_badge(vs_quota),
        delta_color="normal" if vs_quota >= 100 else "inverse",
    )
with k4:
    avg_per_store = total_sales / max(active_stores, 1) / 1e5
    st.metric(
        "Active stores",
        f"{active_stores:,}",
        delta=f"avg ₹{avg_per_store:.1f}L / store",
        delta_color="off",
    )
with k5:
    st.metric(
        "Brands",
        f"{1 if brand_filter != 'All brands' else active_brands}",
        delta=brand_filter if brand_filter != "All brands" else "reporting sales",
        delta_color="off",
    )

chart_col, donut_col = st.columns([1.6, 1])

with chart_col:
    with st.container():
        st.subheader("Monthly pace — sales against target")

        monthly_sales = sales_df.copy()
        monthly_quota = quota_df.copy()
        monthly_budget = budget_df.copy()

        if brand_filter != "All brands":
            monthly_sales = monthly_sales[monthly_sales["BRAND"] == brand_filter]
            monthly_quota = monthly_quota[monthly_quota["BRAND"] == brand_filter]
            monthly_budget = monthly_budget[monthly_budget["BRAND"] == brand_filter]

        ms = monthly_sales.groupby("MONTH")["NET_SALES"].sum().reset_index()
        mq = monthly_quota.groupby("MONTH")["QUOTA"].sum().reset_index()
        mb = monthly_budget.groupby("MONTH")["BUDGET"].sum().reset_index()

        pace_df = ms.merge(mq, on="MONTH", how="outer").merge(mb, on="MONTH", how="outer").fillna(0)
        pace_df = pace_df.sort_values("MONTH")
        pace_df["MONTH_LABEL"] = pace_df["MONTH"].map(MONTH_LABELS)

        fig_pace = go.Figure()
        fig_pace.add_trace(go.Scatter(
            x=pace_df["MONTH_LABEL"], y=pace_df["NET_SALES"] / 1e7,
            mode="lines+markers", name="Sales",
            line=dict(color=COLORS["gold"], width=3),
            marker=dict(size=8, color=COLORS["gold"]),
            fill="tozeroy", fillcolor="rgba(224,178,87,0.15)",
        ))
        fig_pace.add_trace(go.Scatter(
            x=pace_df["MONTH_LABEL"], y=pace_df["BUDGET"] / 1e7,
            mode="lines+markers", name="Budget",
            line=dict(color=COLORS["clay"], width=2, dash="dash"),
            marker=dict(size=6, color=COLORS["clay"]),
        ))
        fig_pace.add_trace(go.Scatter(
            x=pace_df["MONTH_LABEL"], y=pace_df["QUOTA"] / 1e7,
            mode="lines+markers", name="Quota",
            line=dict(color=COLORS["teal"], width=2, dash="dash"),
            marker=dict(size=6, color=COLORS["teal"]),
        ))
        fig_pace.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color=COLORS["ivory"]),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
            margin=dict(l=50, r=20, t=30, b=40),
            height=320,
            yaxis=dict(
                title="₹ cr",
                gridcolor="rgba(58,44,28,0.5)",
                zerolinecolor="rgba(58,44,28,0.5)",
            ),
            xaxis=dict(gridcolor="rgba(58,44,28,0.3)"),
        )
        st.plotly_chart(fig_pace, use_container_width=True)

with donut_col:
    with st.container():
        st.subheader("Sales mix")
        st.caption("by sale type")

        mix_df = fs.groupby("SALES_TYPE")["NET_SALES"].sum().reset_index()
        mix_df = mix_df[mix_df["NET_SALES"] > 0].sort_values("NET_SALES", ascending=False)
        total_mix = mix_df["NET_SALES"].sum()
        mix_df["PCT"] = mix_df["NET_SALES"] / total_mix * 100

        small_mask = mix_df["PCT"] < 2
        if small_mask.any():
            other_val = mix_df.loc[small_mask, "NET_SALES"].sum()
            mix_df = mix_df[~small_mask].copy()
            mix_df = pd.concat([mix_df, pd.DataFrame([{"SALES_TYPE": "Other", "NET_SALES": other_val, "PCT": other_val / total_mix * 100}])], ignore_index=True)

        fig_donut = go.Figure(data=[go.Pie(
            labels=mix_df["SALES_TYPE"],
            values=mix_df["NET_SALES"],
            hole=0.6,
            marker=dict(colors=TYPE_COLORS[:len(mix_df)]),
            textinfo="percent",
            textfont=dict(color=COLORS["ivory"], size=11),
            hovertemplate="%{label}: ₹%{value:,.0f}<br>%{percent}<extra></extra>",
        )])
        fig_donut.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color=COLORS["ivory"]),
            showlegend=True,
            legend=dict(font=dict(size=11, color=COLORS["muted"])),
            margin=dict(l=10, r=10, t=10, b=10),
            height=300,
            annotations=[dict(
                text=f"₹{fmt_cr(total_mix)}<br><span style='font-size:10px;color:{COLORS['faint']}'>CR · TOTAL</span>",
                x=0.5, y=0.5, font_size=18, font_color=COLORS["ivory"],
                showarrow=False,
            )],
        )
        st.plotly_chart(fig_donut, use_container_width=True)

with st.container():
    st.subheader("Brand performance")

    brand_perf = sales_df[sales_df["MONTH"].isin(selected_months)].groupby("BRAND")["NET_SALES"].sum().reset_index()
    brand_quota = quota_df[quota_df["MONTH"].isin(selected_months)].groupby("BRAND")["QUOTA"].sum().reset_index()
    brand_budget = budget_df[budget_df["MONTH"].isin(selected_months)].groupby("BRAND")["BUDGET"].sum().reset_index()

    bp = brand_perf.merge(brand_quota, on="BRAND", how="outer").merge(brand_budget, on="BRAND", how="outer").fillna(0)
    bp = bp[(bp["NET_SALES"] > 0) | (bp["BUDGET"] > 0)].sort_values("NET_SALES", ascending=False)

    if brand_filter != "All brands":
        bp = bp[bp["BRAND"] == brand_filter]

    max_val = max(bp[["NET_SALES", "QUOTA", "BUDGET"]].max().max(), 1)

    fig_bullet = go.Figure()
    bp_rev = bp.iloc[::-1]
    for _, row in bp_rev.iterrows():
        pct = row["NET_SALES"] / row["BUDGET"] * 100 if row["BUDGET"] > 0 else 0
        color = COLORS["sage"] if pct >= 100 else (COLORS["gold"] if pct >= 95 else COLORS["rose"])
        fig_bullet.add_trace(go.Bar(
            y=[row["BRAND"]],
            x=[row["NET_SALES"] / 1e7],
            orientation="h",
            marker=dict(color=color, opacity=0.8),
            name=row["BRAND"],
            showlegend=False,
            hovertemplate=f"{row['BRAND']}: ₹{fmt_cr(row['NET_SALES'])} cr ({pct:.0f}% of budget)<extra></extra>",
        ))

    for _, row in bp_rev.iterrows():
        if row["BUDGET"] > 0:
            fig_bullet.add_trace(go.Scatter(
                x=[row["BUDGET"] / 1e7], y=[row["BRAND"]],
                mode="markers", marker=dict(symbol="line-ns", size=16, line_width=3, color=COLORS["clay"]),
                showlegend=False, hovertemplate=f"Budget: ₹{fmt_cr(row['BUDGET'])} cr<extra></extra>",
            ))
        if row["QUOTA"] > 0:
            fig_bullet.add_trace(go.Scatter(
                x=[row["QUOTA"] / 1e7], y=[row["BRAND"]],
                mode="markers", marker=dict(symbol="line-ns", size=16, line_width=3, color=COLORS["teal"]),
                showlegend=False, hovertemplate=f"Quota: ₹{fmt_cr(row['QUOTA'])} cr<extra></extra>",
            ))

    fig_bullet.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLORS["ivory"], size=12),
        margin=dict(l=120, r=30, t=20, b=30),
        height=max(len(bp) * 38, 200),
        xaxis=dict(title="₹ cr", gridcolor="rgba(58,44,28,0.4)"),
        yaxis=dict(gridcolor="rgba(58,44,28,0.2)"),
        barmode="overlay",
    )
    st.plotly_chart(fig_bullet, use_container_width=True)
    st.caption(f":orange[|] Budget  :green[|] Quota  — bar color: green ≥100%, gold 95-100%, red <95% of budget")

leader_col, hist_col = st.columns([1.4, 1])

with leader_col:
    with st.container():
        st.subheader("Store leaderboard")
        st.caption("net sales & achievement vs quota")

        store_sales = fs.groupby(["STORE_CODE", "BRAND"])["NET_SALES"].sum().reset_index()
        store_quota = fq.groupby(["STORE_CODE", "BRAND"])["QUOTA"].sum().reset_index()
        store_df = store_sales.merge(store_quota, on=["STORE_CODE", "BRAND"], how="left").fillna(0)
        store_df["ACH_PCT"] = store_df.apply(lambda r: r["NET_SALES"] / r["QUOTA"] * 100 if r["QUOTA"] > 0 else None, axis=1)

        top_stores = store_df.nlargest(10, "NET_SALES")[["STORE_CODE", "BRAND", "NET_SALES", "ACH_PCT"]].copy()
        top_stores["NET_SALES"] = top_stores["NET_SALES"].apply(lambda v: f"₹{fmt_cr(v)} cr")
        top_stores["ACH_PCT"] = top_stores["ACH_PCT"].apply(lambda v: f"{v:.0f}%" if pd.notna(v) else "—")
        top_stores.columns = ["Store", "Brand", "Net sales", "vs Quota"]

        st.markdown("**Top performers**")
        st.dataframe(top_stores, hide_index=True, use_container_width=True)

        bottom_stores = store_df[store_df["QUOTA"] > 0].nsmallest(6, "ACH_PCT")[["STORE_CODE", "BRAND", "NET_SALES", "ACH_PCT"]].copy()
        bottom_stores["NET_SALES"] = bottom_stores["NET_SALES"].apply(lambda v: f"₹{fmt_cr(v)} cr")
        bottom_stores["ACH_PCT"] = bottom_stores["ACH_PCT"].apply(lambda v: f"{v:.0f}%" if pd.notna(v) else "—")
        bottom_stores.columns = ["Store", "Brand", "Net sales", "vs Quota"]

        st.markdown("**Needs attention — lowest achievement**")
        st.dataframe(bottom_stores, hide_index=True, use_container_width=True)

with hist_col:
    with st.container():
        st.subheader("Achievement spread")

        ach_df = store_df[store_df["QUOTA"] > 0].copy()
        ach_df["ACH"] = ach_df["NET_SALES"] / ach_df["QUOTA"] * 100

        bins = [0, 70, 85, 100, 115, float("inf")]
        labels = ["<70%", "70–85%", "85–100%", "100–115%", ">115%"]
        bin_colors = [COLORS["rose"], "#D98F4A", COLORS["gold"], COLORS["sage"], COLORS["teal"]]

        ach_df["BIN"] = pd.cut(ach_df["ACH"], bins=bins, labels=labels, right=False)
        hist_data = ach_df["BIN"].value_counts().reindex(labels).fillna(0).reset_index()
        hist_data.columns = ["Range", "Count"]

        fig_hist = go.Figure(data=[go.Bar(
            x=hist_data["Range"],
            y=hist_data["Count"],
            marker=dict(color=bin_colors, opacity=0.9),
            text=hist_data["Count"].astype(int),
            textposition="outside",
            textfont=dict(color=COLORS["ivory"], size=12),
        )])
        fig_hist.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color=COLORS["ivory"]),
            margin=dict(l=30, r=20, t=20, b=40),
            height=300,
            xaxis=dict(title="% of quota", gridcolor="rgba(58,44,28,0.3)"),
            yaxis=dict(title="Stores", gridcolor="rgba(58,44,28,0.4)"),
        )
        st.plotly_chart(fig_hist, use_container_width=True)
        st.caption(f"{len(ach_df):,} stores · % of quota achieved")

st.divider()
st.caption(
    "**Coverage:** 1 Jan – 16 Jun 2026 · ~1,056 stores · 14 brands. "
    "**Sales** = net amount (returns/refunds deducted). "
    "**Budget** & **Quota** are daily targets summed across the selected period. "
    "**Jun is a partial month** (sales through the 16th). All values in ₹ crore unless noted."
)

st.divider()
st.subheader(":material/chat: Ask the data")
st.caption("Powered by Snowflake Cortex Agent · METRO_SALES_AGENT")

AGENT_NAME = "METRO_BRANDS_DEMO.PUBLIC.METRO_SALES_AGENT"
SEMANTIC_VIEW = "METRO_BRANDS_DEMO.PUBLIC.METRO_BRANDS_SALES_VIEW"


def call_cortex_agent(messages):
    conn = st.connection("snowflake")
    session = conn.session()
    sf_conn = session.connection

    host = sf_conn.rest._host
    token = sf_conn.rest.token

    url = f"https://{host}/api/v2/cortex/agent:run"
    headers = {
        "Authorization": f"Snowflake Token=\"{token}\"",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    payload = {
        "agent_name": AGENT_NAME,
        "messages": messages,
        "model": "auto",
        "tools": [
            {
                "tool_spec": {
                    "type": "cortex_analyst_text_to_sql",
                    "name": "analyst"
                }
            }
        ],
        "tool_resources": {
            "analyst": {
                "semantic_view": SEMANTIC_VIEW
            }
        }
    }
    resp = requests.post(url, json=payload, headers=headers, timeout=90)
    resp.raise_for_status()

    all_content = []
    for line in resp.text.split("\n"):
        if line.startswith("data: ") and "[DONE]" not in line:
            try:
                d = json.loads(line[6:])
                if "message" in d and "content" in d.get("message", {}):
                    all_content.extend(d["message"]["content"])
                delta = d.get("delta", {})
                for c in delta.get("content", []):
                    all_content.append(c)
            except:
                pass

    return all_content


def parse_agent_response(content_blocks):
    text_parts = []
    sql = ""
    analyst_text = ""

    for block in content_blocks:
        if block.get("type") == "text":
            text_parts.append(block.get("text", ""))
        elif block.get("type") == "tool_results":
            tr = block.get("tool_results", {})
            for item in tr.get("content", []):
                if item.get("type") == "json":
                    j = item.get("json", {})
                    if j.get("sql"):
                        sql = j["sql"]
                    if j.get("text"):
                        analyst_text = j["text"]

    return {
        "text": "".join(text_parts),
        "sql": sql,
        "analyst_text": analyst_text,
    }


if "agent_messages" not in st.session_state:
    st.session_state.agent_messages = []

for msg in st.session_state.agent_messages:
    with st.chat_message(msg["role"]):
        if msg.get("analyst_text"):
            st.markdown(msg["analyst_text"])
        if msg.get("sql"):
            st.code(msg["sql"], language="sql")
        if msg.get("df") is not None:
            st.dataframe(msg["df"], use_container_width=True)
        if msg.get("text"):
            st.markdown(msg["text"])

if prompt := st.chat_input("Ask about sales, budgets, quotas, forecasts..."):
    st.session_state.agent_messages.append({"role": "user", "text": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Agent thinking..."):
            api_messages = [
                {"role": "user", "content": [{"type": "text", "text": prompt}]}
            ]

            try:
                content_blocks = call_cortex_agent(api_messages)
                parsed = parse_agent_response(content_blocks)

                if parsed["analyst_text"]:
                    st.markdown(parsed["analyst_text"])

                response_df = None
                if parsed["sql"]:
                    st.code(parsed["sql"], language="sql")
                    try:
                        conn = st.connection("snowflake")
                        response_df = conn.query(parsed["sql"])
                        st.dataframe(response_df, use_container_width=True)
                    except Exception as e:
                        st.error(f"SQL execution error: {e}")

                if parsed["text"]:
                    st.markdown(parsed["text"])

                st.session_state.agent_messages.append({
                    "role": "assistant",
                    "text": parsed["text"],
                    "sql": parsed["sql"],
                    "analyst_text": parsed["analyst_text"],
                    "df": response_df,
                })

            except Exception as e:
                st.error(f"Agent error: {e}")
                st.session_state.agent_messages.append({
                    "role": "assistant",
                    "text": f"Error: {e}",
                    "sql": "",
                    "analyst_text": "",
                    "df": None,
                })
