"""
HTML report generator.

Produces a fully self-contained HTML file with embedded Plotly charts showing:
  - Price trend over time per store
  - WoW change heatmap (store × category)
  - Biggest WoW price movers (top 10 up / top 5 down)
  - Sortable/searchable product table with all four metrics
"""
from datetime import datetime
from typing import Optional

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def generate_report(
    df: pd.DataFrame,
    metrics_df: pd.DataFrame,
    store_summary: pd.DataFrame,
    basket_df: pd.DataFrame,
    price_index_df: pd.DataFrame,
    output_path: str = "report.html",
):
    figs: dict = {}

    if not df.empty:
        df2 = df.copy()
        df2["date"] = df2["scraped_at"].dt.normalize()
        daily = df2.groupby(["store", "date"])["price"].mean().reset_index()
        fig = px.line(
            daily,
            x="date",
            y="price",
            color="store",
            title="Average Price Trend by Store (CZK)",
            labels={"price": "Avg Price (CZK)", "date": "Date", "store": "Store"},
        )
        fig.update_layout(hovermode="x unified", height=400)
        figs["trend"] = fig.to_html(include_plotlyjs=False, full_html=False, div_id="chart-trend")

    if not metrics_df.empty:
        pivot = metrics_df.pivot_table(
            values="wow", index="store", columns="category", aggfunc="mean"
        )
        if not pivot.empty:
            fig = px.imshow(
                pivot,
                text_auto=".1f",
                color_continuous_scale="RdYlGn_r",
                color_continuous_midpoint=0,
                title="Week-over-Week Price Change % by Store & Category",
                labels={"color": "WoW %"},
            )
            figs["heatmap"] = fig.to_html(include_plotlyjs=False, full_html=False, div_id="chart-heatmap")

        wow_valid = metrics_df[metrics_df["wow"].notna()].copy()
        if not wow_valid.empty:
            top_up = wow_valid.nlargest(10, "wow")
            top_down = wow_valid.nsmallest(5, "wow")
            movers = pd.concat([top_up, top_down]).drop_duplicates().sort_values("wow")
            movers["label"] = movers["name"].str[:35] + " (" + movers["store"] + ")"
            colors = ["#d73027" if x > 0 else "#1a9850" for x in movers["wow"]]
            fig = go.Figure(
                go.Bar(
                    x=movers["wow"],
                    y=movers["label"],
                    orientation="h",
                    marker_color=colors,
                    text=movers["wow"].apply(lambda v: f"{v:+.2f}%"),
                    textposition="outside",
                )
            )
            fig.update_layout(
                title="Biggest WoW Price Movers",
                xaxis_title="WoW %",
                height=max(380, len(movers) * 36),
                margin=dict(l=320),
            )
            figs["movers"] = fig.to_html(include_plotlyjs=False, full_html=False, div_id="chart-movers")

    # Basket cost chart
    if not basket_df.empty:
        colors = [
            f"hsl({int(120 - 120 * (row.premium_pct / max(basket_df.premium_pct.max(), 1)))}, 70%, 45%)"
            for _, row in basket_df.iterrows()
        ]
        labels = [
            f"{row.basket_cost:.2f} CZK" + (f"  (+{row.premium_pct:.0f}%)" if row.premium_pct > 0 else "  (cheapest)")
            for _, row in basket_df.iterrows()
        ]
        fig = go.Figure(go.Bar(
            x=basket_df["basket_cost"],
            y=basket_df["store"],
            orientation="h",
            marker_color=colors,
            text=labels,
            textposition="outside",
        ))
        fig.update_layout(
            title="Market Basket Cost by Store (sum of category averages, CZK)",
            xaxis_title="Basket Cost (CZK)",
            height=max(300, len(basket_df) * 55),
            margin=dict(r=200),
            xaxis=dict(range=[0, basket_df["basket_cost"].max() * 1.35]),
        )
        figs["basket"] = fig.to_html(include_plotlyjs=False, full_html=False, div_id="chart-basket")

    # Category price index heatmap
    if not price_index_df.empty:
        fig = px.imshow(
            price_index_df,
            text_auto=".0f",
            color_continuous_scale="RdYlGn_r",
            color_continuous_midpoint=110,
            zmin=100,
            title="Price Index by Store & Category (cheapest store = 100)",
            labels={"color": "Index"},
        )
        fig.update_layout(xaxis_title="Category", yaxis_title="Store", height=350)
        figs["price_index"] = fig.to_html(include_plotlyjs=False, full_html=False, div_id="chart-price-index")

    html = _build_html(metrics_df, store_summary, figs)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Report saved → {output_path}")


# ---------------------------------------------------------------------------
# HTML building blocks
# ---------------------------------------------------------------------------

def _fmt_pct(val) -> str:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return '<span class="na">N/A</span>'
    color = "#c0392b" if val > 0 else "#27ae60" if val < 0 else "#888"
    arrow = "▲" if val > 0 else "▼" if val < 0 else "■"
    return f'<span style="color:{color};font-weight:600">{arrow} {abs(val):.2f}%</span>'


def _build_html(metrics_df: pd.DataFrame, store_summary: pd.DataFrame, figs: dict) -> str:
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    # Store summary cards
    cards_html = ""
    if not store_summary.empty:
        for _, row in store_summary.iterrows():
            cards_html += f"""
      <div class="card">
        <h3>{row['store']}</h3>
        <div class="kv"><span>Products tracked</span><strong>{row['products_tracked']}</strong></div>
        <div class="kv"><span>Avg price</span><strong>{row['avg_price_czk']:.2f} CZK</strong></div>
        <hr/>
        <div class="kv"><span>DoD</span>{_fmt_pct(row.get('dod_avg'))}</div>
        <div class="kv"><span>WoW</span>{_fmt_pct(row.get('wow_avg'))}</div>
        <div class="kv"><span>MoM</span>{_fmt_pct(row.get('mom_avg'))}</div>
        <div class="kv"><span>YoY</span>{_fmt_pct(row.get('yoy_avg'))}</div>
      </div>"""
    else:
        cards_html = '<p class="muted">No data yet. Run with --seed or --scrape.</p>'

    # Products table rows
    table_rows = ""
    if not metrics_df.empty:
        for _, r in metrics_df.sort_values(["store", "category", "name"]).iterrows():
            table_rows += f"""
        <tr>
          <td>{r['store']}</td>
          <td>{r['category']}</td>
          <td>{r['name']}</td>
          <td>{r['unit']}</td>
          <td class="price">{r['current_price']:.2f}&nbsp;CZK</td>
          <td>{_fmt_pct(r['dod'])}</td>
          <td>{_fmt_pct(r['wow'])}</td>
          <td>{_fmt_pct(r['mom'])}</td>
          <td>{_fmt_pct(r['yoy'])}</td>
        </tr>"""
    else:
        table_rows = '<tr><td colspan="9" class="empty">No data.</td></tr>'

    trend   = figs.get("trend",   "<p class='muted'>Not enough data for trend chart.</p>")
    heatmap = figs.get("heatmap", "<p class='muted'>Not enough data for heatmap.</p>")
    movers  = figs.get("movers",  "<p class='muted'>Not enough data for movers chart.</p>")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1.0"/>
<title>Czech Grocery Price Tracker</title>
<script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
<style>
  *{{box-sizing:border-box;margin:0;padding:0}}
  body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;
        background:#f4f6f9;color:#2c3e50}}
  .header{{background:linear-gradient(135deg,#1a3a5c,#2e86c1);color:#fff;
           padding:24px 40px}}
  .header h1{{font-size:1.7em;letter-spacing:.3px}}
  .header p{{opacity:.75;margin-top:6px;font-size:.92em}}
  .container{{max-width:1440px;margin:0 auto;padding:24px 40px}}
  .section{{background:#fff;border-radius:10px;padding:22px 24px;
            margin-bottom:20px;box-shadow:0 1px 4px rgba(0,0,0,.08)}}
  .section h2{{font-size:1.05em;color:#1a3a5c;margin-bottom:14px;
               padding-bottom:10px;border-bottom:2px solid #ebf0f7}}
  .cards{{display:flex;gap:14px;flex-wrap:wrap}}
  .card{{background:#fff;border:1px solid #dde3ec;border-radius:8px;
         padding:16px 18px;flex:1;min-width:190px;
         box-shadow:0 1px 3px rgba(0,0,0,.05)}}
  .card h3{{font-size:.95em;color:#1a3a5c;margin-bottom:10px}}
  .card hr{{border:none;border-top:1px solid #eee;margin:8px 0}}
  .kv{{display:flex;justify-content:space-between;align-items:center;
       font-size:.84em;margin:4px 0}}
  .kv span{{color:#7f8c8d}}
  .na{{color:#bdc3c7;font-size:.82em}}
  .muted{{color:#95a5a6;font-size:.88em;padding:8px 0}}
  .search input{{width:100%;padding:8px 12px;border:1px solid #dde3ec;
                 border-radius:6px;font-size:.88em;outline:none}}
  .search input:focus{{border-color:#2e86c1}}
  table{{width:100%;border-collapse:collapse;font-size:.83em;margin-top:10px}}
  th{{background:#1a3a5c;color:#fff;padding:9px 12px;text-align:left;
      white-space:nowrap;font-weight:500}}
  th.sortable{{cursor:pointer;user-select:none}}
  th.sortable:hover{{background:#2e86c1}}
  td{{padding:7px 12px;border-bottom:1px solid #f0f3f7}}
  tr:hover td{{background:#f7faff}}
  .price{{font-weight:600;white-space:nowrap}}
  .empty{{text-align:center;padding:20px;color:#95a5a6}}
  @media(max-width:768px){{.container{{padding:12px 16px}}}}
</style>
</head>
<body>
<div class="header">
  <h1>Czech Grocery Price Tracker</h1>
  <p>Rohlik.cz &bull; Kaufland.cz &bull; Billa.cz &bull; Lidl.cz &bull; Albert.cz &bull; Penny.cz &mdash; Last updated: {now}</p>
</div>
<div class="container">

  <div class="section">
    <h2>Price Level Comparison</h2>
    {figs.get("basket", "<p class='muted'>Not enough data.</p>")}
    {figs.get("price_index", "")}
    <p class="muted" style="margin-top:8px;font-size:.78em">
      Basket = sum of average prices across all 5 categories per store &bull;
      Index 100 = cheapest store in that category
    </p>
  </div>

  <div class="section">
    <h2>Store Summary</h2>
    <div class="cards">{cards_html}</div>
    <p class="muted" style="margin-top:10px;font-size:.78em">
      DoD = Day-over-Day &bull; WoW = Week-over-Week &bull;
      MoM = Month-over-Month &bull; YoY = Year-over-Year &bull;
      Red ▲ = price rose &bull; Green ▼ = price fell
    </p>
  </div>

  <div class="section">
    <h2>Price Trend</h2>
    {trend}
  </div>

  <div class="section">
    <h2>WoW Heatmap (Store × Category)</h2>
    {heatmap}
  </div>

  <div class="section">
    <h2>Biggest WoW Price Movers</h2>
    {movers}
  </div>

  <div class="section">
    <h2>All Products</h2>
    <div class="search" style="margin-bottom:12px">
      <input id="search" type="text" placeholder="Search by name, store, category…" oninput="filterRows()"/>
    </div>
    <table id="tbl">
      <thead>
        <tr>
          <th class="sortable" onclick="sortTable(0)">Store</th>
          <th class="sortable" onclick="sortTable(1)">Category</th>
          <th class="sortable" onclick="sortTable(2)">Product</th>
          <th>Unit</th>
          <th class="sortable" onclick="sortTable(4)">Price</th>
          <th class="sortable" onclick="sortTable(5)">DoD</th>
          <th class="sortable" onclick="sortTable(6)">WoW</th>
          <th class="sortable" onclick="sortTable(7)">MoM</th>
          <th class="sortable" onclick="sortTable(8)">YoY</th>
        </tr>
      </thead>
      <tbody>{table_rows}</tbody>
    </table>
  </div>

</div>
<script>
function filterRows(){{
  const q=document.getElementById('search').value.toLowerCase();
  document.querySelectorAll('#tbl tbody tr').forEach(r=>{{
    r.style.display=r.textContent.toLowerCase().includes(q)?'':'none';
  }});
}}
let sortDir={{}};
function sortTable(col){{
  const tb=document.querySelector('#tbl tbody');
  const rows=[...tb.rows];
  sortDir[col]=(sortDir[col]||1)*-1;
  rows.sort((a,b)=>{{
    const av=a.cells[col]?a.cells[col].textContent.replace(/[^0-9.\-]/g,''):0;
    const bv=b.cells[col]?b.cells[col].textContent.replace(/[^0-9.\-]/g,''):0;
    const an=parseFloat(av),bn=parseFloat(bv);
    if(!isNaN(an)&&!isNaN(bn)) return (an-bn)*sortDir[col];
    return av.localeCompare(bv)*sortDir[col];
  }});
  rows.forEach(r=>tb.appendChild(r));
}}
</script>
</body>
</html>"""
