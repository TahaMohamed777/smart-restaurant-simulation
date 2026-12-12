"""Primal simplex for packing LPs with nonnegative coefficients."""
from .config import checked,number
from .probability import expected

def simplex(profits,coefficients,limits):
    n,m=len(profits),len(limits)
    if not n or len(coefficients)!=m or any(len(r)!=n for r in coefficients):
        raise ValueError("Invalid tableau dimensions.")
    if any(x<0 for row in coefficients for x in row):
        raise ValueError("This packing solver requires nonnegative resource coefficients.")
    if any(b<0 for b in limits):
        return dict(status="infeasible",iterations=[],objective=None)
    table=[list(map(float,row))+[float(j==i) for j in range(m)]+[float(limits[i])]
           for i,row in enumerate(coefficients)]
    table.append([-float(v) for v in profits]+[0.0]*(m+1))
    basis=list(range(n,n+m))
    steps=[]
    for _ in range(1000):
        steps.append(dict(tableau=[row.copy() for row in table],basis=basis.copy()))
        enter=next((j for j,v in enumerate(table[-1][:-1]) if v < -1e-8),None)
        if enter is None:
            solution=[0.]*n
            for row,col in enumerate(basis):
                if col<n:
                    solution[col]=max(0,table[row][-1])
            usage=[sum(x*a for x,a in zip(solution,row)) for row in coefficients]
            return dict(status="optimal",solution=solution,objective=sum(x*p for x,p in zip(solution,profits)),
                        remaining=[b-u for b,u in zip(limits,usage)],usage=usage,iterations=steps)
        eligible=[i for i,row in enumerate(table[:-1]) if row[enter]>1e-8]
        if not eligible:
            return dict(status="unbounded",iterations=steps,objective=None)
        leave=min(eligible,key=lambda i:(round(table[i][-1]/table[i][enter],10),basis[i]))
        pivot=table[leave][enter]
        table[leave]=[v/pivot for v in table[leave]]
        for i,row in enumerate(table):
            if i!=leave:
                multiple=row[enter]
                table[i]=[a-multiple*b for a,b in zip(row,table[leave])]
        steps[-1].update(enter=enter,leave=leave)
        basis[leave]=enter
    return dict(status="iteration_limit",objective=None,iterations=steps)

def plan(config,budget=None,minutes=None):
    c=checked(config)
    menu=c["menu"]
    stock=c["ingredients"]
    minutes=min(c["system"]["chef"],c["system"]["station"])*c["duration"] if minutes is None else number(minutes,"kitchen minutes",-1e9)
    budget=5000 if budget is None else number(budget,"budget",-1e9)
    costs=[sum(stock[k]["cost"]*q for k,q in m["recipe"].items())+m["direct"]
           +c["costs"]["electricity_per_prep_min"]*expected(m["prep"]) for m in menu]
    profits=[m["price"]-cost for m,cost in zip(menu,costs)]
    constraints=[(k,[m["recipe"].get(k,0) for m in menu],i["initial"]) for k,i in stock.items()]
    constraints.extend([("Kitchen minutes",[expected(m["prep"]) for m in menu],minutes),
                        ("Production budget",costs,budget)])
    constraints.extend((m["name"]+" demand",[float(j==i) for j in range(len(menu))],m["max_demand"])
                       for i,m in enumerate(menu))
    labels,matrix,limits=zip(*constraints)
    result=simplex(profits,matrix,limits)
    if result["status"]=="optimal":
        rounded=[int(x+1e-10) for x in result["solution"]]
        if all(sum(x*a for x,a in zip(rounded,row))<=b+1e-9 for row,b in zip(matrix,limits)):
            result["feasible_whole_meals"]=rounded
            result["whole_contribution"]=sum(x*p for x,p in zip(rounded,profits))
    return result | dict(names=[m["name"] for m in menu],profits=profits,labels=labels,matrix=matrix,limits=limits)
