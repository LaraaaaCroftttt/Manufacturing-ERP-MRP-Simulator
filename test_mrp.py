import tempfile
import unittest
from pathlib import Path
from database import initialize,load_data,save_run,history
from mrp import plan

class MRPTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'test.db'
        initialize(self.path)
        self.data=load_data(self.path)

    def test_seed(self):
        self.assertEqual(len(self.data['items']),13)
        self.assertEqual(len(self.data['demand']),24)
        self.assertFalse(initialize(self.path))

    def test_inventory_and_lots(self):
        rows,orders,_=plan(self.data)
        items={i['id']:i for i in self.data['items']}
        self.assertEqual(len(rows),156)
        for r in rows:
            self.assertEqual(r['ending_stock'],r['opening_stock']+r['scheduled_receipts']+r['planned_receipt']-r['gross_requirement'])
            self.assertGreaterEqual(r['ending_stock'],r['safety_stock'])
        for o in orders:
            self.assertEqual(o['quantity']%items[o['item_id']]['lot_size'],0)
            self.assertEqual(o['release_week'],o['due_week']-o['lead_weeks'])
            self.assertEqual(o['expedite'],o['release_week']<1)

    def test_shared_component_explosion(self):
        rows,orders,_=plan(self.data)
        for r in rows:
            dependent=sum(o['quantity']*b['qty_per'] for b in self.data['bom'] for o in orders
                if b['child_id']==r['item_id'] and b['parent_id']==o['item_id'] and o['effective_release_week']==r['week'])
            independent=sum(d['qty'] for d in self.data['demand'] if d['item_id']==r['item_id'] and d['week']==r['week'])
            self.assertEqual(r['gross_requirement'],dependent+independent)

    def test_cycle_rejected(self):
        self.data['bom'].append(dict(parent_id='SA-100',child_id='FG-100',qty_per=1))
        with self.assertRaises(ValueError):
            plan(self.data)

    def test_supplier_delay(self):
        self.data['scheduled_receipts'].append(dict(item_id='RM-101',week=12,qty=100))
        base,_,_=plan(self.data)
        delayed,orders,m=plan(self.data,0,'S01',2)
        lookup=lambda rows,w:next(r for r in rows if r['item_id']=='RM-101' and r['week']==w)['scheduled_receipts']
        self.assertEqual(lookup(base,2),300)
        self.assertEqual(lookup(delayed,2),0)
        self.assertEqual(lookup(delayed,4),300)
        self.assertEqual(m['displaced_receipts'],1)
        self.assertTrue(all(o['lead_weeks']==5 for o in orders if o['item_id']=='RM-101'))

    def test_scenario(self):
        _,_,baseline=plan(self.data)
        _,_,surge=plan(self.data,20)
        self.assertGreater(surge['fg_demand'],baseline['fg_demand'])

    def test_audit(self):
        _,orders,m=plan(self.data,20,'S01',2)
        run=save_run(orders,20,'S01',2,self.path)
        r=history(self.path)[0]
        self.assertEqual(r['run_id'],run)
        self.assertEqual(r['planned_orders'],len(orders))
        self.assertEqual(r['expedite_orders'],m['expedite_orders'])
        self.assertEqual(r['purchase_value_eur'],m['purchase_value_cents']/100)

if __name__=='__main__':
    unittest.main()
