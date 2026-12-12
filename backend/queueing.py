"""FCFS pools with exact time integrals."""
from collections import OrderedDict
from math import factorial
from statistics import mean

def avg(values):
    return mean(values) if values else 0

class Pool:
    def __init__(self,name,count,warmup):
        self.name,self.last,self.warmup=name,0,warmup
        self.waiting=OrderedDict()
        self.dispatching=False
        self.units=[dict(id=i+1,order=None,active=True,state="available",busy=0.,staffed=0.,completed=0)
                    for i in range(count)]
        self.area_q=self.area_system=self.maximum=self.arrivals=0
        self.waits,self.times,self.services=[],[],[]

    def integrate(self,now):
        span=max(0,now-max(self.last,self.warmup))
        if span>0:
            self.maximum=max(self.maximum,len(self.waiting))
        self.area_q+=span*len(self.waiting)
        self.area_system+=span*(len(self.waiting)+sum(u["order"] is not None for u in self.units))
        for u in self.units:
            u["busy"]+=span*(u["order"] is not None)
            u["staffed"]+=span*(u["active"] or u["order"] is not None)
        self.last=now

    def add(self,now,order,action):
        self.integrate(now)
        self.waiting[order]=(now,action)
        self.arrivals+=now>=self.warmup

    def remove(self,now,order):
        self.integrate(now)
        self.waiting.pop(order,None)

    def available(self):
        return next((u for u in self.units if u["active"] and u["order"] is None),None)

    def begin(self,now,unit,order,arrival,state):
        self.integrate(now)
        unit.update(order=order,arrival=arrival,started=now,state=state)
        if arrival>=self.warmup:
            self.waits.append(now-arrival)

    def dispatch(self,now):
        if self.dispatching:
            return
        self.dispatching=True
        try:
            while self.waiting and (unit:=self.available()) is not None:
                self.integrate(now)
                order,(arrival,action)=self.waiting.popitem(last=False)
                self.begin(now,unit,order,arrival,"busy")
                action(unit)
        finally:
            self.dispatching=False
        if now>=self.warmup:
            self.maximum=max(self.maximum,len(self.waiting))

    def release(self,now,unit):
        self.integrate(now)
        if unit["arrival"]>=self.warmup:
            self.times.append(now-unit["arrival"])
            self.services.append(now-unit["started"])
        unit["completed"]+=now>=self.warmup
        unit.update(order=None,state="available" if unit["active"] else "on break")

    def shift(self,now,count):
        self.integrate(now)
        for u in self.units:
            u["active"]=u["id"]<=count
            if u["order"] is None:
                u["state"]="available" if u["active"] else "on break"

    def metrics(self,now):
        self.integrate(now)
        span=max(0,now-self.warmup)
        staffed=sum(u["staffed"] for u in self.units)
        return dict(c=len(self.units),arrival_rate=60*self.arrivals/span if span else 0,
                    service_rate=60/avg(self.services) if avg(self.services) else 0,
                    utilization=sum(u["busy"] for u in self.units)/staffed if staffed else 0,
                    Lq=self.area_q/span if span else 0,Ls=self.area_system/span if span else 0,
                    Wq=avg(self.waits),Ws=avg(self.times),max_queue=self.maximum,
                    throughput=60*len(self.times)/span if span else 0,completed=len(self.times),
                    units=[dict(id=u["id"],completed=u["completed"],
                                utilization=u["busy"]/u["staffed"] if u["staffed"] else 0) for u in self.units])

def mmc(rate,service,c):
    a=rate/service
    rho=a/c
    if rho>=1:
        return dict(stable=False,utilization=rho,warning="Unstable: arrival rate meets or exceeds capacity.")
    tail=a**c/factorial(c)/(1-rho)
    p=tail/(sum(a**k/factorial(k) for k in range(c))+tail)
    wait=p/(c*service-rate)
    return dict(stable=True,utilization=rho,Lq=rate*wait,Ls=rate*(wait+1/service),
                Wq=60*wait,Ws=60*(wait+1/service))
