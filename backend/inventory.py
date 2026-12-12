"""Atomic recipe reservation and per-ingredient inventory position."""
from collections import Counter
from math import floor
from .probability import stream,sample,observed_draw

class Inventory:
    def __init__(self,sim):
        self.sim=sim
        self.spec=sim.config["ingredients"]
        self.level={k:i["initial"] for k,i in self.spec.items()}
        self.on_order=Counter()
        self.consumed=Counter()
        self.area=Counter()
        self.shortages=Counter()
        self.purchase=Counter()
        self.sequence=Counter()
        self.last=0
        self.movements={k:[] for k in self.spec} if sim.trace else {}
        self.cycle=Counter()
        self.due={k:[] for k in self.spec}

    def record(self,k,kind,before,order=None,**details):
        if not self.sim.trace:
            return
        due = min(self.due[k],default=None)
        self.movements[k].append(dict(t=self.sim.now,cycle=self.cycle[k]+1,kind=kind,
                                      before=before,after=self.level[k],order=order and order["id"],
                                      until_due=None if due is None else max(0,due-self.sim.now),**details))

    def integrate(self):
        span=max(0,self.sim.now-max(self.sim.config["warmup"],self.last))
        for k,v in self.level.items():
            self.area[k]+=v*span
        self.last=self.sim.now

    def requirements(self,order,meal):
        recipe=Counter(meal["recipe"])
        pack=self.sim.config["delivery_packaging"]
        if order["type"]=="delivery" and pack:
            recipe[pack]+=1
        return recipe

    def reserve(self,order):
        recipe=self.requirements(order,order["meal"])
        first_check = not order.get("recipe_checked")
        order["recipe_checked"] = True
        missing=[k for k,q in recipe.items() if self.level[k]+1e-9<q]
        if missing and first_check:
            for k,q in recipe.items():
                self.record(k,"Unfilled request",self.level[k],order,demand=q,
                            demand_digits=order["menu_digits"],shortage=max(0,q-self.level[k]))
        original_available = not missing
        if missing and not order.get("stockout"):
            order["stockout"]=True
            self.shortages.update(missing)
            self.sim.log("inventory","Stockout: "+", ".join(missing),order,missing=missing)
        if missing and self.sim.config["stock_response"]=="alternative":
            for meal in self.sim.config["menu"]:
                alt=self.requirements(order,meal)
                if all(self.level[k]+1e-9>=q for k,q in alt.items()):
                    self.sim.log("inventory",f"Alternative accepted: {meal['name']}",order)
                    recipe=alt
                    order["meal"]=meal
                    missing=[]
                    break
        if missing:
            if self.sim.config["stock_policy"]=="continuous":
                self.review()
            return False
        self.integrate()
        for k,q in recipe.items():
            before=self.level[k]
            self.level[k]=max(0,before-q)
            self.consumed[k]+=q
            new_demand = first_check and original_available
            kind = ("Demand" if new_demand else
                    "Alternative reserved" if not original_available else "Backorder filled")
            self.record(k,kind,before,order,demand=q if new_demand else None,
                        demand_digits=order["menu_digits"] if new_demand else None,shortage=0)
        order["reserved"]=dict(recipe)
        order["ingredients"]=sum(q*self.spec[k]["cost"] for k,q in recipe.items())
        self.sim.money["ingredients"]+=order["ingredients"]
        self.sim.log("inventory","Recipe reserved and deducted",order,
                     stock={k:self.level[k] for k in recipe})
        if self.sim.config["stock_policy"]=="continuous":
            self.review()
        return True

    def release_reservation(self,order):
        recipe=order.pop("reserved",None)
        if not recipe:
            return
        self.integrate()
        for k,q in recipe.items():
            before=self.level[k]
            self.level[k]+=q
            self.consumed[k]-=q
            self.record(k,"Reservation returned",before,order)
        self.sim.money["ingredients"]-=order.pop("ingredients")
        self.sim.log("inventory","Unused recipe returned to stock",order,
                     stock={k:self.level[k] for k in recipe})

    def review(self):
        for k,s in self.spec.items():
            position=self.level[k]+self.on_order[k]
            if self.sim.config["stock_policy"]=="periodic":
                amount=max(0,s["target"]-position)
            else:
                lots=floor((s["reorder"]-position)/s["quantity"])+1 if position<=s["reorder"] else 0
                amount=lots*s["quantity"]
            if amount<=0:
                continue
            self.on_order[k]+=amount
            self.sequence[k]+=1
            spec=s["lead"]
            rng=stream(self.sim.config["seed"],"supplier",k,self.sequence[k])
            delay,digits=observed_draw(rng,lambda: sample(spec,rng),self.sim.trace and spec["kind"]!="fixed")
            eta=self.sim.now+max(.001,delay*self.sim.config["supplier_delay"])
            if self.sim.trace:
                self.due[k].append(eta)
                self.record(k,"Purchase ordered",self.level[k],quantity=amount,
                            lead_digits=digits,lead_time=eta-self.sim.now)
            self.sim.log("inventory",f"Purchase order: {amount:g} {s['unit']} {k} (ETA +{eta-self.sim.now:.1f} min)")
            self.sim.at(eta,self.receive,k,amount)

    def receive(self,k,amount):
        self.integrate()
        self.on_order[k]-=amount
        before=self.level[k]
        self.level[k]+=amount
        if self.sim.trace:
            self.due[k].remove(self.sim.now)
            self.cycle[k]+=1
            self.record(k,"Supplier receipt",before,received=amount)
        self.purchase[k]+=amount*self.spec[k]["cost"]
        self.sim.log("inventory",f"Supplier delivered {amount:g} {self.spec[k]['unit']} {k}",
                     stock={k:self.level[k]})
        self.sim.retry_stock()
        if self.sim.config["stock_policy"]=="continuous":
            self.review()

    def summary(self):
        self.integrate()
        span=max(0,self.sim.now-self.sim.config["warmup"])
        rows={}
        for k,s in self.spec.items():
            holding=self.area[k]*s["holding"]/60
            shortage=self.shortages[k]*s["shortage"]
            rows[k]=dict(unit=s["unit"],current=self.level[k],on_order=self.on_order[k],
                         safety=s["safety"],average=self.area[k]/span if span else 0,
                         consumed=self.consumed[k],holding=holding,purchasing=self.purchase[k],
                         shortage=shortage,stockouts=self.shortages[k],waste=0,
                         total=holding+shortage+self.purchase[k])
        return rows
