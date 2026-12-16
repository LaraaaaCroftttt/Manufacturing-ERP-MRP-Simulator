"""Interactive MRP planning workbench."""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from database import initialize,load_data,save_run,history,HISTORY_SQL
from mrp import plan

st.set_page_config(page_title="Manufacturing ERP | MRP Workbench",layout="wide")
initialize()
data=load_data()
suppliers={s['id']:s['name'] for s in data['suppliers']}
items={i['id']:i['description'] for i in data['items']}
st.sidebar.header("Scenario settings")
demand_pct=st.sidebar.slider("Finished-goods demand adjustment (%)",-20,40,0,5)
supplier=st.sidebar.selectbox("Supplier disruption",[None,*suppliers],format_func=lambda x:suppliers.get(x,"No disruption"))
delay=st.sidebar.slider("Additional lead time / receipt delay (weeks)",0,3,2,disabled=supplier is None) if supplier else 0
st.sidebar.caption("12 weekly buckets • Jan–Mar 2027\n\nFictional data; unconstrained planning only.")
rows,orders,m=plan(data,demand_pct,supplier,delay)
_,_,base=plan(data)
r=pd.DataFrame(rows)
o=pd.DataFrame(orders)
o['Supplier']=o['supplier_id'].map(suppliers).fillna("Internal production")
o['Purchase value (€)']=o['cost_cents']/100
o['Status']=o['expedite'].map({True:'Expedite / past due',False:'Standard timing'})
o['week_label']=o['due_week'].map(lambda x:f"W{x:02}")
buy=o[o['kind']=='BUY']
color='#107D83'
ink='#263F57'
risk='#C45738'
palette=[ink,color,risk,'#8499AB']
def chart(fig):
    fig.update_layout(height=310,margin=dict(l=12,r=12,t=22,b=12),
        legend=dict(orientation="h",y=1.13),font=dict(size=12),
        paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)')
    fig.update_yaxes(gridcolor='#E1E7EC')
    st.plotly_chart(fig,width="stretch")

def table(frame):
    st.dataframe(frame,width="stretch",hide_index=True)

def csv_button(frame,name):
    st.download_button("Download CSV",frame.to_csv(index=False).encode(),file_name=name,mime="text/csv",key=name)

st.title("Manufacturing ERP | MRP Workbench")
st.caption("ELECTRONICS MANUFACTURING  ·  13 MATERIALS  ·  4 SUPPLIERS  ·  Q1 2027")
st.subheader("Planning outlook")
k=st.columns(5)
k[0].metric("Finished-goods demand",f"{m['fg_demand']:,}",f"{m['fg_demand']-base['fg_demand']:+,}")
k[1].metric("Planned purchase value",f"€{m['purchase_value_cents']/100:,.0f}",f"€{(m['purchase_value_cents']-base['purchase_value_cents'])/100:+,.0f}",delta_color="off")
k[2].metric("Purchase orders",m['purchase_orders'],m['purchase_orders']-base['purchase_orders'],delta_color="off")
k[3].metric("Production orders",m['production_orders'],m['production_orders']-base['production_orders'],delta_color="off")
k[4].metric("Expedite exceptions",m['expedite_orders'],m['expedite_orders']-base['expedite_orders'],delta_color="inverse")
if m['expedite_orders']:
    st.warning(f"{m['expedite_orders']} planned orders across {m['expedite_skus']} materials require release before week 1. Standard lead times cannot meet these dates.")
else:
    st.success("No planned orders require release before the horizon.")
if m['displaced_receipts']:
    st.info(f"{m['displaced_receipts']} scheduled receipt lines moved beyond the planning horizon.")
overview,detail,planned,master,audit=st.tabs(["Overview","MRP detail","Planned orders","Master data & BOM","SQL audit"])
with overview:
    a,b=st.columns(2)
    with a:
        st.subheader("Finished-goods demand & planned production")
        fg=r[r['item_id'].isin({d['item_id'] for d in data['demand']})]
        weekly=fg.groupby('week',as_index=False)[['gross_requirement','planned_receipt']].sum()
        fig=go.Figure()
        fig.add_scatter(x=weekly.week,y=weekly.gross_requirement,name="Demand",mode="lines+markers",line=dict(color=ink,width=3))
        fig.add_bar(x=weekly.week,y=weekly.planned_receipt,name="Planned production",marker_color=color,opacity=.72)
        fig.update_layout(xaxis_title="Planning week",yaxis_title="Finished-goods units")
        fig.update_xaxes(dtick=1)
        chart(fig)
    with b:
        st.subheader("Planned purchase value by due week")
        spend=buy.groupby('due_week',as_index=False)['Purchase value (€)'].sum()
        fig=px.bar(spend,x="due_week",y="Purchase value (€)",color_discrete_sequence=[color],labels={'due_week':'Receipt due week'})
        fig.update_xaxes(dtick=1)
        chart(fig)
    a,b=st.columns([1,1])
    with a:
        st.subheader("Supplier purchase exposure")
        s=buy.groupby('Supplier',as_index=False)['Purchase value (€)'].sum().sort_values('Purchase value (€)')
        fig=px.bar(s,x='Purchase value (€)',y='Supplier',orientation='h',color_discrete_sequence=[ink])
        chart(fig)
    with b:
        st.subheader("Orders requiring expedition")
        e=o[o.expedite].groupby(['due_week','kind']).size().reset_index(name='Orders')
        if e.empty:
            st.info("No expedite exceptions.")
        else:
            fig=px.bar(e,x='due_week',y='Orders',color='kind',barmode='group',
                       color_discrete_map={'BUY':risk,'MAKE':ink},labels={'due_week':'Receipt due week','kind':'Order type'})
            fig.update_xaxes(dtick=1)
            chart(fig)
    st.subheader("Planning exceptions")
    table(o[o.expedite][['item_id','description','Supplier','due_week','release_week','quantity','Status']].sort_values(['release_week','item_id']))
with detail:
    sku=st.selectbox("Material",list(items),format_func=lambda x:f"{x} | {items[x]}")
    f=r[r.item_id==sku].copy()
    st.subheader(items[sku])
    fig=go.Figure()
    for col,name,clr in [('gross_requirement','Gross requirements',ink),('scheduled_receipts','Scheduled receipts','#8499AB'),('planned_receipt','Planned receipts',color)]:
        fig.add_bar(x=f.week,y=f[col],name=name,marker_color=clr)
    fig.add_scatter(x=f.week,y=f.ending_stock,name="Projected ending stock",mode="lines+markers",line=dict(color=risk,width=3))
    fig.update_layout(barmode='group',xaxis_title="Planning week",yaxis_title="Material units")
    fig.update_xaxes(dtick=1)
    chart(fig)
    st.caption("Projected ending stock includes assumed on-time planned receipts, even when release timing is infeasible.")
    table(f.drop(columns=['item_id','description','kind']))
    csv_button(f,"mrp_detail.csv")
with planned:
    a,b=st.columns(2)
    kind=a.selectbox("Order type",["All","BUY","MAKE"])
    status=b.checkbox("Expedite exceptions only")
    v=o.copy()
    if kind!="All": v=v[v.kind==kind]
    if status: v=v[v.expedite]
    v=v[['item_id','description','kind','Supplier','due_week','release_week','effective_release_week','lead_weeks','quantity','Purchase value (€)','Status']].sort_values(['release_week','item_id'])
    st.caption("Release week ≤ 0 means the standard release date precedes the horizon. Effective release week 1 is used for component explosion; it does not resolve lateness.")
    table(v)
    csv_button(v,"planned_orders.csv")
with master:
    st.subheader("Multi-level bill of materials")
    bom=pd.DataFrame(data['bom'])
    root=st.selectbox("Parent assembly",["All",*sorted(bom.parent_id.unique())],format_func=lambda x:x if x=="All" else f"{x} | {items[x]}")
    if root!="All": bom=bom[bom.parent_id==root]
    bom['Parent']=bom.parent_id.map(items)
    bom['Component']=bom.child_id.map(items)
    table(bom[['parent_id','Parent','child_id','Component','qty_per']])
    st.subheader("Item master")
    im=pd.DataFrame(data['items'])
    im['Supplier']=im.supplier_id.map(suppliers).fillna("Internal")
    im['Unit purchase price (€)']=im.unit_cost_cents/100
    table(im.drop(columns=['supplier_id','unit_cost_cents']))
    st.subheader("Scheduled receipts (original plan)")
    table(pd.DataFrame(data['scheduled_receipts']))
with audit:
    st.subheader("SQLite scenario audit")
    st.write("Save the current scenario and its planned order lines to the local database. Changing sliders does not write audit records.")
    if st.button("Save scenario to SQLite",type="primary"):
        run=save_run(orders,demand_pct,supplier,delay)
        st.success(f"Scenario saved as run {run}.")
    h=pd.DataFrame(history())
    if h.empty:
        st.info("No saved scenarios yet.")
    else:
        table(h)
        csv_button(h,"scenario_history.csv")
    with st.expander("SQL used for scenario history"):
        st.code(HISTORY_SQL,language="sql")
with st.expander("Model assumptions and KPI definitions"):
    st.markdown("""
- Independent demand drives finished-good requirements. Parent planned release quantities generate dependent component demand, including shared parts.
- Net requirements restore safety stock after scheduled receipts and gross requirements; planned receipts round up to fixed lot multiples.
- The horizon starts on 4 January 2027. Supplier delays shift existing scheduled receipts and add to affected purchase lead times.
- The model assumes planned receipts arrive on their due dates. Orders requiring pre-horizon release are flagged, and dependent requirements are compressed into week 1 when necessary. These exceptions are not a feasible execution plan.
- Existing assembly scheduled receipts are treated as already committed; their upstream components are not re-exploded.
- Planned purchase value covers new purchase orders only (quantity × fixed unit purchase price), excluding existing receipts, labor, freight, overhead and tax.
- No finite capacity, alternate sourcing, actual order placement or validated operational recommendations.
""")
