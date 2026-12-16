"""Time-phased, unconstrained MRP with parent-before-child explosion."""
from collections import defaultdict, deque

WEEKS=12

def sequence(items,bom):
    children=defaultdict(list)
    indegree={i:0 for i in items}
    for b in bom:
        p,c,q=b['parent_id'],b['child_id'],b['qty_per']
        if p not in items or c not in items or q<=0 or items[p]['kind']!='MAKE':
            raise ValueError('Invalid BOM')
        children[p].append((c,q))
        indegree[c]+=1
    queue=deque(sorted(i for i,d in indegree.items() if not d))
    result=[]
    while queue:
        p=queue.popleft()
        result.append(p)
        for c,_ in children[p]:
            indegree[c]-=1
            if indegree[c]==0:
                queue.append(c)
    if len(result)!=len(items):
        raise ValueError('BOM contains a cycle')
    return result,children

def plan(data,demand_pct=0,supplier_id=None,delay_weeks=0):
    if not isinstance(demand_pct,int) or demand_pct < -100:
        raise ValueError('Invalid demand adjustment')
    if not isinstance(delay_weeks,int) or delay_weeks<0:
        raise ValueError('Invalid supplier delay')
    if supplier_id is not None and supplier_id not in {s['id'] for s in data['suppliers']}:
        raise ValueError('Unknown supplier')
    if supplier_id is None:
        delay_weeks=0
    items={i['id']:i for i in data['items']}
    order,children=sequence(items,data['bom'])
    gross=defaultdict(int)
    receipts=defaultdict(int)
    outside=0
    fg_demand=0
    for d in data['demand']:
        if d['item_id'] not in items or not 1<=d['week']<=WEEKS or d['qty']<0:
            raise ValueError('Invalid demand row')
        q=(d['qty']*(100+demand_pct)+50)//100
        gross[d['item_id'],d['week']]+=q
        fg_demand+=q
    for r in data['scheduled_receipts']:
        i=items[r['item_id']]
        w=r['week']+(delay_weeks if supplier_id and i['supplier_id']==supplier_id else 0)
        if w>WEEKS:
            outside+=1
        else:
            receipts[i['id'],w]+=r['qty']
    rows=[]
    orders=[]
    for sku in order:
        i=items[sku]
        stock=i['opening_stock']
        lead=i['lead_weeks']+(delay_weeks if supplier_id and i['supplier_id']==supplier_id else 0)
        releases=defaultdict(int)
        local=[]
        for w in range(1,WEEKS+1):
            g=gross[sku,w]
            sr=receipts[sku,w]
            before=stock+sr-g
            net=max(0,i['safety_stock']-before)
            lot=i['lot_size']
            qty=((net+lot-1)//lot)*lot
            if qty:
                release=w-lead
                effective=max(1,release)
                releases[effective]+=qty
                orders.append(dict(item_id=sku,description=i['description'],kind=i['kind'],supplier_id=i['supplier_id'],
                    due_week=w,release_week=release,effective_release_week=effective,quantity=qty,
                    lead_weeks=lead,expedite=release<1,cost_cents=qty*i['unit_cost_cents']))
                for child,mult in children[sku]:
                    gross[child,effective]+=qty*mult
            ending=before+qty
            local.append(dict(item_id=sku,description=i['description'],kind=i['kind'],week=w,
                gross_requirement=g,opening_stock=stock,scheduled_receipts=sr,pre_plan_balance=before,
                safety_stock=i['safety_stock'],net_requirement=net,planned_receipt=qty,ending_stock=ending))
            stock=ending
        for row in local:
            row['planned_release']=releases[row['week']]
        rows.extend(local)
    metrics=dict(fg_demand=fg_demand,purchase_value_cents=sum(o['cost_cents'] for o in orders),
        purchase_orders=sum(o['kind']=='BUY' for o in orders),production_orders=sum(o['kind']=='MAKE' for o in orders),
        expedite_orders=sum(o['expedite'] for o in orders),expedite_skus=len({o['item_id'] for o in orders if o['expedite']}),
        displaced_receipts=outside)
    return rows,orders,metrics
