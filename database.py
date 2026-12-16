"""Reproducible fictional master data and SQLite planning audit."""
import sqlite3
from pathlib import Path
from datetime import datetime, timezone

DB = Path(__file__).with_name("manufacturing.db")
SCHEMA = """
CREATE TABLE suppliers(id TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE items(id TEXT PRIMARY KEY, description TEXT NOT NULL, kind TEXT CHECK(kind IN ('MAKE','BUY')),
 supplier_id TEXT REFERENCES suppliers(id), lead_weeks INTEGER CHECK(lead_weeks>=0),
 lot_size INTEGER CHECK(lot_size>0), opening_stock INTEGER CHECK(opening_stock>=0),
 safety_stock INTEGER CHECK(safety_stock>=0), unit_cost_cents INTEGER CHECK(unit_cost_cents>=0));
CREATE TABLE bom(parent_id TEXT REFERENCES items(id), child_id TEXT REFERENCES items(id),
 qty_per INTEGER CHECK(qty_per>0), PRIMARY KEY(parent_id,child_id));
CREATE TABLE demand(item_id TEXT REFERENCES items(id), week INTEGER CHECK(week BETWEEN 1 AND 12),
 qty INTEGER CHECK(qty>=0), PRIMARY KEY(item_id,week));
CREATE TABLE scheduled_receipts(item_id TEXT REFERENCES items(id), week INTEGER CHECK(week BETWEEN 1 AND 12),
 qty INTEGER CHECK(qty>=0), PRIMARY KEY(item_id,week));
CREATE TABLE plan_runs(id INTEGER PRIMARY KEY, created_at TEXT NOT NULL, demand_pct INTEGER,
 supplier_id TEXT REFERENCES suppliers(id), delay_weeks INTEGER);
CREATE TABLE plan_orders(run_id INTEGER REFERENCES plan_runs(id), item_id TEXT REFERENCES items(id),
 due_week INTEGER, release_week INTEGER, qty INTEGER, cost_cents INTEGER, expedite INTEGER,
 PRIMARY KEY(run_id,item_id,due_week));
"""
SUPPLIERS = [('S01','Aurora Semiconductors'),('S02','Vertex Electronics'),('S03','Northline Metals'),('S04','Meridian Connections')]
ITEMS = [
 ('FG-100','Motion controller','MAKE',None,1,25,100,20,0),
 ('FG-200','Sensor gateway','MAKE',None,1,25,80,15,0),
 ('SA-100','Logic board','MAKE',None,1,50,180,30,0),
 ('SA-200','Power board','MAKE',None,1,50,120,20,0),
 ('SA-300','Enclosure kit','MAKE',None,1,50,160,20,0),
 ('RM-101','Microcontroller','BUY','S01',3,100,500,100,1450),
 ('RM-102','Printed circuit board','BUY','S02',2,100,650,100,620),
 ('RM-103','Capacitor','BUY','S02',2,500,2800,500,35),
 ('RM-104','Power MOSFET','BUY','S01',3,200,1200,200,205),
 ('RM-105','Voltage regulator','BUY','S01',2,100,450,100,180),
 ('RM-106','Aluminum housing','BUY','S03',2,100,450,50,875),
 ('RM-107','Industrial connector','BUY','S04',2,200,900,100,240),
 ('RM-108','Fastener','BUY','S03',1,500,2600,300,18),
]
BOM = [
 ('FG-100','SA-100',1),('FG-100','SA-200',1),('FG-100','SA-300',1),('FG-100','RM-107',2),
 ('FG-200','SA-100',1),('FG-200','SA-300',1),('FG-200','RM-105',1),('FG-200','RM-107',1),
 ('SA-100','RM-101',1),('SA-100','RM-102',1),('SA-100','RM-103',4),('SA-100','RM-105',1),
 ('SA-200','RM-102',1),('SA-200','RM-103',6),('SA-200','RM-104',4),('SA-200','RM-107',1),
 ('SA-300','RM-106',1),('SA-300','RM-108',4)]
DEMAND = [(sku,w,q) for sku,series in [('FG-100',[100,115,125,135,150,155,145,165,180,170,155,140]),
 ('FG-200',[75,80,90,100,105,110,95,115,125,120,105,95])] for w,q in enumerate(series,1)]
RECEIPTS = [('RM-101',2,300),('RM-101',5,200),('RM-102',3,400),('RM-103',2,1500),
 ('RM-104',3,400),('RM-105',2,200),('RM-106',3,300),('RM-107',2,600),('RM-108',3,1000),
 ('SA-100',2,100)]

from contextlib import contextmanager

@contextmanager
def connect(path=DB):
    c = sqlite3.connect(path)
    try:
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        with c:
            yield c
    finally:
        c.close()

def initialize(path=DB):
    path=Path(path)
    if path.exists():
        return False
    try:
        with connect(path) as c:
            c.executescript(SCHEMA)
            for table, rows in [('suppliers',SUPPLIERS),('items',ITEMS),('bom',BOM),('demand',DEMAND),('scheduled_receipts',RECEIPTS)]:
                c.executemany(f"INSERT INTO {table} VALUES ({','.join('?' for _ in rows[0])})",rows)
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return True

def load_data(path=DB):
    with connect(path) as c:
        return {t:[dict(r) for r in c.execute(f"SELECT * FROM {t} ORDER BY 1,2")]
                for t in ['suppliers','items','bom','demand','scheduled_receipts']}

def save_run(orders, demand_pct, supplier_id, delay_weeks, path=DB):
    with connect(path) as c:
        cur=c.execute("INSERT INTO plan_runs(created_at,demand_pct,supplier_id,delay_weeks) VALUES (?,?,?,?)",
                      (datetime.now(timezone.utc).isoformat(timespec='seconds'),demand_pct,supplier_id,delay_weeks))
        run_id=cur.lastrowid
        c.executemany("INSERT INTO plan_orders VALUES (?,?,?,?,?,?,?)",
                      [(run_id,o['item_id'],o['due_week'],o['release_week'],o['quantity'],o['cost_cents'],int(o['expedite'])) for o in orders])
        return run_id

HISTORY_SQL = """SELECT r.id AS run_id,r.created_at,r.demand_pct,
 COALESCE(s.name,'None') AS affected_supplier,r.delay_weeks,
 COUNT(o.item_id) AS planned_orders,
 COALESCE(SUM(o.expedite),0) AS expedite_orders,
 ROUND(COALESCE(SUM(o.cost_cents),0)/100.0,2) AS purchase_value_eur
 FROM plan_runs r LEFT JOIN suppliers s ON s.id=r.supplier_id
 LEFT JOIN plan_orders o ON o.run_id=r.id
 GROUP BY r.id ORDER BY r.id DESC"""

def history(path=DB):
    with connect(path) as c:
        return [dict(r) for r in c.execute(HISTORY_SQL)]

if __name__ == '__main__':
    print("Created fictional ERP database." if initialize() else "Existing ERP database preserved.")
    for name,rows in load_data().items():
        print(f"{name}: {len(rows)} records")
