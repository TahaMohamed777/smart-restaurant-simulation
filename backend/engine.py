"""A deterministic calendar of stochastic restaurant events, in minutes."""
from collections import Counter, OrderedDict
from heapq import heappush, heappop
from itertools import count
from math import ceil
from .config import checked,clock
from .probability import stream,sample,expected,observed_draw
from .queueing import Pool,avg
from .inventory import Inventory
from .finance import summarize

TERMINAL={"completed","cancelled","rejected"}
WAITING={"cashier queue","table queue","stock queue","kitchen queue"}

class Simulation:
    def __init__(self,config,trace=True):
        self.config=checked(config)
        c=self.config
        self.now=0
        self.closing=min(c["duration"],(clock(c["closing"])-clock(c["opening"]))%1440 or 1440)
        self.limit=c["duration"]+(c["drain_limit"] if c["drain"] else 0)
        self.trace=trace
        self.calendar=[]
        self.serial=count()
        self.events=[]
        self.series=[]
        self.orders={}
        self.stock_wait=OrderedDict()
        self.pools={k:Pool(k,n,c["warmup"]) for k,n in c["system"].items()}
        self.inventory=Inventory(self)
        self.initial_stock=dict(self.inventory.level)
        self.money=Counter()
        self.last_labor=0
        self.active=0
        self.arrivals_rng=stream(c["seed"],"arrivals")
        self.event_count=0
        self.at(0,self.log,"system","Restaurant opened")
        self.at(0,self.inventory_tick)
        self.at(0,self.snapshot)
        self.at(self.closing,self.log,"system","Order intake closed")
        for shift in c["shifts"]:
            self.at(shift["at"],self.shift,shift["resource"],int(shift["count"]))
        self.schedule_arrivals()

    def at(self,when,fn,*args):
        heappush(self.calendar,(when,next(self.serial),fn,args))

    def after(self,delay,fn,*args):
        self.at(self.now+delay,fn,*args)

    def draw(self,d,key,tag):
        return sample(d,stream(self.config["seed"],key,tag))

    def period(self,t):
        return next((p for p in self.config["periods"] if t<p["end"]),self.config["periods"][-1])

    def schedule_arrivals(self):
        start=0
        c=self.config
        for p in [*c["periods"],dict(c["periods"][-1],end=self.closing)]:
            end=min(p["end"],self.closing)
            rate=p["rate"]*c["demand_factor"]/60
            t=start
            if rate>0:
                while t<end:
                    rng = self.arrivals_rng
                    if c["arrival_mode"]=="poisson":
                        gap, digits = observed_draw(rng, lambda: rng.expovariate(rate), self.trace)
                    else:
                        spec = c["arrival_gap"]
                        gap, digits = observed_draw(rng, lambda: sample(spec,rng), self.trace and spec["kind"]!="fixed")
                        gap = max(.01,gap/expected(spec)/rate)
                    t += gap
                    if t<end:
                        self.at(t,self.arrive,digits)
                    if len(self.calendar)>20000:
                        raise ValueError("Arrival count exceeds the 20,000-order limit. Reduce duration or demand.")
            start=end
            if end>=self.closing:
                break

    def log(self,kind,message,order=None,resource=None,stock=None,missing=None,**details):
        if not self.trace:
            return
        event=dict(t=round(self.now,5),type=kind,message=message,
                   queues={k:len(p.waiting) for k,p in self.pools.items()}|{"stock":len(self.stock_wait)})
        if order:
            event.update(order=order["id"],customer=order["id"],state=order["state"],
                         channel=order["type"],meal=order["meal"]["name"])
        if resource:
            pool,unit=resource
            event.update(resource=pool,employee=unit["id"],unit_state=unit["state"])
        if stock is not None:
            event["stock"]=stock
        if missing:
            event["missing"]=missing
        self.events.append(event | details)

    def snapshot(self):
        if not self.trace:
            return
        counts=Counter(o["state"] for o in self.orders.values())
        finance=summarize(self,self.inventory.summary())
        self.series.append(dict(t=round(self.now,4),arrivals=len(self.orders),completed=counts["completed"],
                                waiting=sum(len(p.waiting) for p in self.pools.values())+len(self.stock_wait),
                                queues={k:len(p.waiting) for k,p in self.pools.items()},
                                tables=sum(u["order"] is not None for u in self.pools["table"].units),
                                revenue=finance["revenue"],cost=finance["total_cost"],
                                profit=finance["net_profit"],stock=dict(self.inventory.level)))
        self.after(max(5,self.config["duration"]/180),self.snapshot)

    def labor(self):
        regular=max(0,min(self.now,self.closing)-min(self.last_labor,self.closing))
        overtime=max(0,self.now-max(self.last_labor,self.closing))
        costs=self.config["costs"]
        rate=sum(costs[k]*sum(u["active"] or u["order"] is not None for u in p.units)
                 for k,p in self.pools.items())
        self.money["labor"]+=regular*rate/60
        premium=overtime*rate*costs["overtime_multiplier"]/60
        self.money["labor"]+=premium
        self.money["overtime"]+=premium
        drivers=self.pools["driver"].units
        self.money["driver_pay"]+=costs["driver"]*(regular+overtime*costs["overtime_multiplier"])/60*sum(
            u["active"] or u["order"] is not None for u in drivers)
        self.last_labor=self.now

    def state(self,o,state,kind,message):
        o["state"]=state
        self.log(kind,message,o)

    def enter(self,o,key,state,action):
        pool=self.pools[key]
        o["state"]=state
        pool.add(self.now,o["id"],action)
        self.log(key,f"Order joined {key} queue",o)
        self.dispatch(key)

    def dispatch(self,key):
        if key!="chef":
            self.pools[key].dispatch(self.now)
            return
        pool=self.pools["chef"]
        station=self.pools["station"]
        while pool.waiting and (chef:=pool.available()) and (slot:=station.available()):
            pool.integrate(self.now)
            oid,(arrival,action)=pool.waiting.popitem(last=False)
            pool.begin(self.now,chef,oid,arrival,"preparing")
            station.arrivals+=self.now>=station.warmup
            station.begin(self.now,slot,oid,self.now,"in use")
            self.log("station","Cooking station assigned",self.orders[oid],("station",slot))
            action(chef,slot)
        if self.now>=pool.warmup:
            pool.maximum=max(pool.maximum,len(pool.waiting))

    def release(self,key,unit,o,dispatch=True):
        self.labor()
        self.pools[key].release(self.now,unit)
        self.log(key,f"{key.capitalize()} released",o,(key,unit))
        if dispatch:
            self.dispatch(key)

    def shift(self,key,count):
        self.labor()
        self.pools[key].shift(self.now,count)
        for unit in self.pools[key].units:
            self.log("shift",f"{key.capitalize()} shift change",resource=(key,unit))
        self.dispatch("chef" if key=="station" else key)

    def arrive(self,arrival_digits=None):
        c=self.config
        key=len(self.orders)+1
        menu_rng = stream(c["seed"],key,"menu")
        weights = [m["weight"] for m in c["menu"]]
        (pick,), menu_digits = observed_draw(menu_rng, lambda: menu_rng.choices(c["menu"],weights,k=1), self.trace)
        channel="delivery" if stream(c["seed"],key,"channel").random()<c["delivery_share"] else "dine-in"
        size=1 if channel=="delivery" else max(1,ceil(self.draw(c["party"],key,"party")))
        order=dict(id=key,type=channel,meal=pick,original_price=pick["price"],
                   arrival=self.now,party=size,state="received",wait=0,table=None,menu_digits=menu_digits)
        self.orders[key]=order
        self.active+=1
        self.log("arrival","Customer arrived",order,arrival_digits=arrival_digits)
        self.after(self.draw(c["patience"],key,"patience"),self.abandon,order)
        self.enter(order,"cashier","cashier queue",lambda u:self.cashier_start(order,u))

    def abandon(self,o):
        if o["state"] in WAITING:
            self.lose(o,"cancelled","Customer patience expired")
        elif o["state"]=="ordering":
            o["patience_expired"]=True

    def cashier_start(self,o,u):
        o["wait"]+=self.now-u["arrival"]
        self.state(o,"ordering","cashier","Order placement started")
        spec = self.config["cashier_time"]
        rng = stream(self.config["seed"],o["id"],"cashier")
        duration, digits = observed_draw(rng,lambda: sample(spec,rng),self.trace and spec["kind"]!="fixed")
        self.log("cashier","Cashier assigned",o,("cashier",u),service_digits=digits)
        self.after(duration,self.cashier_end,o,u)

    def cashier_end(self,o,u):
        self.release("cashier",u,o)
        if o.get("patience_expired"):
            self.lose(o,"cancelled","Customer patience expired during placement")
        elif o["type"]=="delivery":
            self.try_stock(o)
        elif o["party"]>self.config["table_capacity"]:
            self.lose(o,"cancelled","Party exceeds table capacity")
        else:
            self.enter(o,"table","table queue",lambda u:self.seat(o,u))

    def seat(self,o,u):
        o["table"]=u
        o["table_wait"]=self.now-u["arrival"]
        o["wait"]+=o["table_wait"]
        u["state"]="occupied"
        o["state"]="seated"
        self.log("table","Party seated",o,("table",u))
        self.try_stock(o)

    def try_stock(self,o):
        if self.inventory.reserve(o):
            self.enter(o,"chef","kitchen queue",lambda chef,slot:self.prepare(o,chef,slot))
        elif self.config["stock_response"]=="wait":
            self.stock_wait[o["id"]]=self.now
            self.state(o,"stock queue","inventory","Order waiting for stock")
        else:
            self.lose(o,"rejected","Required ingredients unavailable")

    def retry_stock(self):
        for oid,start in list(self.stock_wait.items()):
            o=self.orders[oid]
            if self.inventory.reserve(o):
                self.stock_wait.pop(oid)
                o["wait"]+=self.now-start
                self.enter(o,"chef","kitchen queue",lambda chef,slot,o=o:self.prepare(o,chef,slot))

    def inventory_tick(self):
        self.inventory.review()
        if self.config["stock_policy"]=="periodic":
            self.after(self.config["review_every"],self.inventory_tick)

    def prepare(self,o,chef,slot):
        o.pop("reserved",None)
        o["wait"]+=self.now-chef["arrival"]
        o["prep_start"]=self.now
        self.state(o,"preparing","kitchen","Meal preparation started")
        self.log("chef","Chef assigned",o,("chef",chef))
        self.money["preparation"]+=o["meal"]["direct"]
        self.after(self.draw(o["meal"]["prep"],o["id"],"meal:"+o["meal"]["name"]),self.ready,o,chef,slot)

    def ready(self,o,chef,slot):
        o["prep"]=self.now-o["prep_start"]
        self.money["preparation"]+=o["prep"]*self.config["costs"]["electricity_per_prep_min"]
        self.release("station",slot,o,False)
        self.release("chef",chef,o)
        self.state(o,"ready","kitchen","Meal ready")
        if o["type"]=="delivery":
            self.enter(o,"driver","delivery queue",lambda u:self.pickup(o,u))
        else:
            self.enter(o,"waiter","waiter queue",lambda u:self.serve(o,u))

    def serve(self,o,u):
        o["wait"]+=self.now-u["arrival"]
        self.state(o,"being served","dine-in","Waiter is serving the order")
        self.log("waiter","Waiter assigned",o,("waiter",u))
        self.after(self.draw(self.config["waiter_time"],o["id"],"waiter"),self.dine,o,u)

    def dine(self,o,u):
        self.release("waiter",u,o)
        self.state(o,"dining","dine-in","Party started dining")
        self.after(self.draw(self.config["dining_time"],o["id"],"dining"),self.checkout,o)

    def checkout(self,o):
        self.complete(o)
        self.release("table",o["table"],o)
        o["table"]=None

    def pickup(self,o,u):
        o["delivery_wait"]=self.now-u["arrival"]
        o["wait"]+=o["delivery_wait"]
        u["state"]="collecting"
        self.state(o,"pickup","delivery","Driver waiting for pickup")
        self.log("driver","Driver assigned",o,("driver",u))
        self.after(self.draw(self.config["driver_pickup"],o["id"],"pickup"),self.depart,o,u)

    def depart(self,o,u):
        c=self.config
        distance=self.draw(c["delivery_distance"],o["id"],"distance")
        duration=distance*self.draw(c["delivery_time"],o["id"],"travel")*self.period(self.now)["traffic"]
        o.update(delivery=duration,distance=distance)
        fuel=distance*c["costs"]["fuel_per_km"]
        self.money["fuel"]+=fuel
        o["return_fuel"]=fuel
        u["state"]="delivering"
        self.state(o,"out for delivery","delivery","Driver left the restaurant")
        self.log("driver","Outbound trip",o,("driver",u))
        self.after(duration,self.deliver,o,u)

    def deliver(self,o,u):
        self.complete(o)
        u["state"]="returning"
        self.money["fuel"]+=o["return_fuel"]
        self.log("driver","Order delivered. Driver returning",o,("driver",u))
        self.after(o["delivery"]*self.config["driver_return_factor"],self.release,"driver",u,o)

    def complete(self,o):
        self.active-=1
        costs=self.config["costs"]
        o["finished"]=self.now
        key="delivery_sales" if o["type"]=="delivery" else "dine_sales"
        self.money[key]+=o["meal"]["price"]
        if o["type"]=="delivery":
            self.money["delivery_fees"]+=costs["delivery_fee"]
        self.money["extra_revenue"]+=costs["extra_revenue"]
        self.money["other"]+=costs["other_per_order"]
        self.state(o,"completed","finance",f"Recognized EGP {o['meal']['price']+(costs['delivery_fee'] if key=='delivery_sales' else 0)+costs['extra_revenue']:.2f} in revenue")

    def lose(self,o,status,message):
        old=o["state"]
        pool={"cashier queue":"cashier","table queue":"table","kitchen queue":"chef"}.get(old)
        if pool:
            self.pools[pool].remove(self.now,o["id"])
        self.stock_wait.pop(o["id"],None)
        self.active-=1
        self.money["lost_sales"]+=o["original_price"]+(self.config["costs"]["delivery_fee"] if o["type"]=="delivery" else 0)
        self.state(o,status,"loss",message)
        if old=="kitchen queue":
            self.inventory.release_reservation(o)
            self.at(self.now,self.retry_stock)
        if o["table"]:
            self.release("table",o["table"],o)
            o["table"]=None

    def run(self):
        horizon=self.config["duration"]
        while self.calendar and self.calendar[0][0]<=self.limit:
            time,_,fn,args=self.calendar[0]
            if time>horizon and (not self.config["drain"] or (not self.active and not any(
                    u["order"] is not None for u in self.pools["driver"].units))):
                break
            heappop(self.calendar)
            self.now=time
            self.labor()
            fn(*args)
            self.event_count+=1
            if self.event_count>500000:
                raise ValueError("Event limit exceeded. Reduce duration or demand.")
        if self.active or any(u["order"] is not None for u in self.pools["driver"].units):
            self.now=self.limit
        else:
            self.now=max(self.now,horizon)
        self.labor()
        for o in self.orders.values():
            if o["state"]=="preparing":
                self.money["preparation"]+=(self.now-o["prep_start"])*self.config["costs"]["electricity_per_prep_min"]
        if not self.series or self.series[-1]["t"]!=round(self.now,4):
            self.snapshot()
        self.log("system","Run finished")
        return self.results()

    def results(self):
        c=self.config
        cohort=[o for o in self.orders.values() if o["arrival"]>=c["warmup"]]
        done=[o for o in cohort if o["state"]=="completed"]
        lost=[o for o in cohort if o["state"] in ("cancelled","rejected")]
        dine=[o for o in done if o["type"]=="dine-in"]
        delivery=[o for o in done if o["type"]=="delivery"]
        inventory=self.inventory.summary()
        financial=summarize(self,inventory)
        queues={k:p.metrics(self.now) for k,p in self.pools.items()}
        metrics=dict(arrivals=len(cohort),completed=len(done),abandoned=sum(o["state"]=="cancelled" for o in lost),
                     rejected=sum(o["state"]=="rejected" for o in lost),pending=len(cohort)-len(done)-len(lost),
                     lost=len(lost),avg_wait=avg([o["wait"] for o in done]),
                     avg_prep=avg([o["prep"] for o in cohort if "prep" in o]),
                     avg_delivery=avg([o["delivery"] for o in delivery]),
                     delivery_wait=avg([o["delivery_wait"] for o in delivery]),
                     delivery_total=avg([o["finished"]-o["arrival"] for o in delivery]),
                     deliveries=len(delivery),late_deliveries=sum(o["finished"]-o["arrival"]>c["late_minutes"] for o in delivery),
                     delivery_cost=financial.get("driver_pay",0)+financial.get("fuel",0)+sum(
                         o.get("ingredients",0) for o in self.orders.values() if o["type"]=="delivery"),
                     dine_orders=len(dine),table_wait=avg([o["table_wait"] for o in dine]),
                     dine_time=avg([o["finished"]-o["arrival"] for o in dine]),
                     customers_served=sum(o["party"] for o in dine),
                     dine_lost=sum(o["party"] for o in lost if o["type"]=="dine-in"),
                     service_rate=len(done)/len(cohort) if cohort else 0,
                     stockout_rate=sum(o.get("stockout",False) for o in cohort)/len(cohort) if cohort else 0,
                     cost_per_order=financial["total_cost"]/sum(o["state"]=="completed" for o in self.orders.values()) if any(
                         o["state"]=="completed" for o in self.orders.values()) else 0,
                     revenue_per_customer=financial["revenue"]/sum(o["party"] for o in self.orders.values() if o["state"]=="completed") if any(
                         o["state"]=="completed" for o in self.orders.values()) else 0,
                     **financial)
        return dict(config=c,end=self.now,metrics=metrics,queues=queues,inventory=inventory,
                    events=self.events,series=self.series,initial_stock=self.initial_stock,inventory_trace=self.inventory.movements,
                    waits=[o["wait"] for o in done])
