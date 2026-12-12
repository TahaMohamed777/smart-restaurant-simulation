from copy import deepcopy
from unittest import TestCase
from math import isclose
from backend.config import DEFAULT,checked
from backend.engine import Simulation
from backend.experiments import describe,experiments,optimize,queue_validation
from backend.probability import sample,expected,stream
from backend.queueing import Pool
from backend.simplex import simplex,plan

def fixed(n):
    return dict(kind="fixed",a=n)

def scenario(rate=18,**changes):
    c=deepcopy(DEFAULT)
    c.update(duration=120,closing="12:00",drain=False,delivery_share=1,
             periods=[dict(name="Study",end=120,rate=rate,traffic=1)],
             patience=fixed(45),cashier_time=fixed(1),stock_response="reject",
             delivery_distance=fixed(2),delivery_time=fixed(1),driver_pickup=fixed(1))
    c["system"].update(cashier=1,chef=1,station=4,driver=3)
    c["menu"]=[dict(c["menu"][0],prep=fixed(8),weight=1)]
    c["ingredients"]["Meat"].update(initial=100000,reorder=0)
    for v in c["ingredients"].values():
        v.update(initial=100000,reorder=0)
    c.update(changes)
    return c

class SimulationTests(TestCase):
    def test_one_chef_low_demand(self):
        r=Simulation(scenario(4)).run()
        self.assertGreater(r["metrics"]["completed"],0)
        self.assertEqual(r["queues"]["chef"]["c"],1)
        self.assertLess(r["queues"]["chef"]["utilization"],0.8)

    def test_one_chef_high_demand(self):
        r=Simulation(scenario(80)).run()
        self.assertGreater(r["queues"]["chef"]["max_queue"],3)
        self.assertGreater(r["metrics"]["abandoned"],0)

    def test_multiple_chefs_and_station_capacity(self):
        base=scenario(50)
        c=deepcopy(base)
        c["system"]["chef"]=4
        self.assertGreater(Simulation(c).run()["metrics"]["completed"],Simulation(base).run()["metrics"]["completed"])
        c["system"]["station"]=1
        r=Simulation(c).run()
        occupied=set()
        users=set()
        for event in r["events"]:
            if event.get("resource")=="station":
                unit=event["employee"]
                if event["unit_state"]=="in use":
                    self.assertNotIn(unit,occupied)
                    occupied.add(unit)
                elif event["unit_state"]=="available":
                    occupied.remove(unit)
                self.assertLessEqual(len(occupied),1)
            if event.get("resource")=="chef":
                unit=event["employee"]
                if event["unit_state"]=="preparing":
                    self.assertNotIn(unit,users)
                    users.add(unit)
                elif event["unit_state"]=="available":
                    users.remove(unit)
                self.assertLessEqual(len(users),1)

    def test_zero_drivers_preserves_unfinished_work(self):
        c=scenario()
        c["system"]["driver"]=0
        r=Simulation(c).run()
        self.assertEqual(r["metrics"]["deliveries"],0)
        self.assertGreater(r["metrics"]["pending"],0)
        self.assertGreater(r["queues"]["driver"]["Lq"],0)

    def test_driver_is_busy_until_return(self):
        c=scenario(50,patience=fixed(180),driver_return_factor=4,delivery_time=fixed(3))
        c["system"].update(driver=1,chef=4)
        r=Simulation(c).run()
        assignment=None
        for event in r["events"]:
            if event.get("resource")!="driver":
                continue
            if event["unit_state"]=="collecting":
                self.assertIsNone(assignment)
                assignment=event["order"]
            elif event["unit_state"]=="available":
                self.assertEqual(assignment,event["order"])
                assignment=None
            else:
                self.assertEqual(assignment,event["order"])

    def test_insufficient_inventory(self):
        c=scenario()
        c["ingredients"]["Meat"].update(initial=0,lead=fixed(200))
        r=Simulation(c).run()
        self.assertGreater(r["metrics"]["rejected"],0)
        self.assertEqual(r["inventory"]["Meat"]["current"],0)
        self.assertEqual(r["metrics"]["revenue"],0)

    def test_replenishment_and_inventory_nonnegative(self):
        for policy in ("continuous","periodic"):
            with self.subTest(policy=policy):
                c=scenario(50,stock_policy=policy,review_every=8,stock_response="wait")
                c["ingredients"]["Meat"].update(initial=0,reorder=150,quantity=750,target=750,lead=fixed(4))
                r=Simulation(c).run()
                self.assertGreater(r["inventory"]["Meat"]["purchasing"],0)
                self.assertGreater(r["inventory"]["Meat"]["consumed"],0)
                ledger=r["inventory"]["Meat"]
                receipts=[e["stock"]["Meat"] for e in r["events"] if "Meat" in e.get("stock",{})]
                self.assertTrue(receipts)
                self.assertGreaterEqual(min(receipts),0)
                self.assertAlmostEqual(ledger["current"]+ledger["consumed"],ledger["purchasing"]/c["ingredients"]["Meat"]["cost"])

    def test_supplier_delays_are_simulated(self):
        c=scenario(20,stock_response="wait")
        c["ingredients"]["Meat"].update(initial=0,reorder=150,lead=fixed(10))
        fast=Simulation(c).run()
        slow=Simulation(dict(c,supplier_delay=3)).run()
        def delivered(r):
            return next(e["t"] for e in r["events"] if e["message"].startswith("Supplier delivered"))
        self.assertEqual(delivered(fast),10)
        self.assertEqual(delivered(slow),30)

    def test_abandonment_and_reservation_release(self):
        c=scenario(55,patience=fixed(2))
        r=Simulation(c).run()
        self.assertGreater(r["metrics"]["abandoned"],0)
        self.assertTrue(any("Unused recipe returned" in e["message"] for e in r["events"]))
        m=r["metrics"]
        self.assertEqual(m["arrivals"],m["completed"]+m["pending"]+m["abandoned"]+m["rejected"])

    def test_demand_changes_by_period(self):
        c=scenario(periods=[dict(name="Quiet",end=60,rate=0,traffic=1),dict(name="Peak",end=120,rate=60,traffic=1)])
        arrivals=[e for e in Simulation(c).run()["events"] if e["type"]=="arrival"]
        self.assertGreater(len(arrivals),20)
        self.assertTrue(all(60<=e["t"]<120 for e in arrivals))

    def test_zero_arrivals(self):
        r=Simulation(scenario(0)).run()
        self.assertEqual(r["metrics"]["arrivals"],0)
        self.assertLess(r["metrics"]["net_profit"],0)
        self.assertIsNone(r["metrics"]["margin"])

    def test_finance_reconciles_and_revenue_recognized_once(self):
        r=Simulation(scenario(22,drain=True)).run()
        m=r["metrics"]
        revenue_events=[e for e in r["events"] if e["type"]=="finance"]
        self.assertEqual(len(revenue_events),m["completed"])
        self.assertEqual(len({e["order"] for e in revenue_events}),m["completed"])
        self.assertAlmostEqual(m["total_cost"],m["fixed_cost"]+m["variable_cost"])
        self.assertAlmostEqual(m["net_profit"],m["revenue"]-m["total_cost"])
        self.assertEqual(m["revenue"],m["completed"]*(150+24))
        self.assertTrue(all(e["state"]=="completed" for e in revenue_events))

    def test_queue_integrals(self):
        pool=Pool("test",1,0)
        started=[]
        pool.add(0,1,started.append)
        pool.dispatch(0)
        pool.add(2,2,started.append)
        pool.dispatch(2)
        pool.release(5,started[0])
        pool.dispatch(5)
        pool.release(8,started[1])
        r=pool.metrics(10)
        self.assertAlmostEqual(r["Lq"],.3)
        self.assertAlmostEqual(r["Ls"],1.1)
        self.assertAlmostEqual(r["Wq"],1.5)
        self.assertAlmostEqual(r["Ws"],5.5)
        self.assertAlmostEqual(r["utilization"],.8)

    def test_seed_and_trace_independence(self):
        c=scenario()
        a=Simulation(c).run()
        self.assertEqual(a,Simulation(c).run())
        self.assertEqual(a["metrics"],Simulation(c,trace=False).run()["metrics"])
        self.assertNotEqual(a["events"],Simulation(dict(c,seed=124)).run()["events"])

    def test_staffing_shift_no_preemption(self):
        c=scenario(40,shifts=[dict(at=20,resource="chef",count=0),dict(at=40,resource="chef",count=1)])
        r=Simulation(c).run()
        starts=[e["t"] for e in r["events"] if e.get("resource")=="chef" and e["message"]=="Chef assigned"]
        self.assertFalse(any(20<=t<40 for t in starts))
        self.assertTrue(any(t>=40 for t in starts))

    def test_dining_completes_only_after_required_service(self):
        c=scenario(30,delivery_share=0,party=fixed(1),dining_time=fixed(25),drain=True)
        r=Simulation(c).run()
        start,served={},0
        for e in r["events"]:
            if e.get("state")=="dining":
                start.setdefault(e["order"],e["t"])
            if e["type"]=="finance":
                served+=1
                self.assertAlmostEqual(e["t"]-start[e["order"]],25,places=4)
        self.assertGreater(served,0)

    def test_probabilities_support_requested_families(self):
        for d in (fixed(2),dict(kind="uniform",a=1,b=3),dict(kind="normal",a=0,b=5),
                  dict(kind="exponential",a=2),dict(kind="triangular",a=1,b=2,c=3),
                  dict(kind="poisson",a=2),dict(kind="discrete",values=[2],weights=[1])):
            with self.subTest(kind=d["kind"]):
                rng=stream(10,d["kind"])
                observed=sum(sample(d,rng) for _ in range(3000))/3000
                self.assertAlmostEqual(observed,expected(d),delta=.25)

    def test_validation_rejects_invalid_config(self):
        with self.assertRaises(ValueError):
            checked(dict(DEFAULT,delivery_share=1.2))

class DecisionsTests(TestCase):
    def test_mm1_and_mmc_against_simulation(self):
        for rate,service,count in [(12,20,1),(18,12,2)]:
            result=queue_validation(rate,service,count,392,90000)
            self.assertTrue(result["theory"]["stable"])
            self.assertTrue(isclose(result["simulation"]["Wq"],result["theory"]["Wq"],rel_tol=.16))
            self.assertTrue(isclose(result["simulation"]["Lq"],result["little_lq"],rel_tol=.025))
        self.assertFalse(queue_validation(24,12,2,392)["theory"]["stable"])

    def test_replication_statistics(self):
        self.assertEqual(describe([3])["ci95"],None)
        self.assertAlmostEqual(describe([1,2,3])["mean"],2)
        self.assertAlmostEqual(describe([1,2,3])["ci95"][1],2+4.303/(3**.5))
        result=experiments(scenario(replications=3))
        self.assertEqual(len(set(result["seeds"])),3)
        self.assertEqual(len(result["runs"]),3)

    def test_resource_search_exhaustive_and_constraints(self):
        c=scenario(40)
        request=dict(ranges=dict(chef=[1,3]),replications=2,limit=3,objective="profit")
        r=optimize(c,request)
        self.assertTrue(r["exhaustive"])
        self.assertEqual(len(r["candidates"]),3)
        self.assertIsNotNone(r["best"])
        self.assertEqual(r["best"]["score"],max(k["score"] for k in r["candidates"]))
        request["constraints"]={"employees":0}
        self.assertIsNone(optimize(c,request)["best"])

    def test_simplex_feasible_infeasible_and_unbounded(self):
        solved=simplex([5,4],[[6,4],[1,2],[0,1]],[24,6,2])
        self.assertEqual(solved["status"],"optimal")
        self.assertAlmostEqual(solved["objective"],21)
        self.assertEqual(simplex([5],[[1]],[-1])["status"],"infeasible")
        self.assertEqual(simplex([5],[[0]],[10])["status"],"unbounded")
        study=plan(DEFAULT)
        self.assertTrue(all(x>=-1e-7 for x in study["remaining"]))
        self.assertLessEqual(study["whole_contribution"],study["objective"])
