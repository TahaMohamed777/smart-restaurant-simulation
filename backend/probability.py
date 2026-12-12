from hashlib import blake2b
from math import exp, ceil, erf, sqrt, pi
from random import Random

def stream(seed,*key):
    data=repr((seed,*key)).encode()
    return Random(int.from_bytes(blake2b(data,digest_size=16).digest(),"big"))

def observed_draw(rng, draw, observe):
    """Read the first uniform draw without advancing the stream a second time."""
    if not observe:
        return draw(), None
    state = rng.getstate()
    digits = int(rng.random() * 100)
    rng.setstate(state)
    return draw(), digits


def sample(d,rng):
    k,a=d["kind"],d.get("a",0)
    if k=="fixed":
        return a
    if k=="exponential":
        return rng.expovariate(1/a)
    if k=="normal":
        return max(0,rng.gauss(a,d["b"]))
    if k=="discrete":
        return rng.choices(d["values"],d["weights"],k=1)[0]
    if k=="uniform":
        return rng.uniform(a,d["b"])
    if k=="triangular":
        return rng.triangular(a,d["c"],d["b"])
    blocks=max(1,ceil(a/20))
    count=0
    for _ in range(blocks):
        limit,product=exp(-a/blocks),rng.random()
        while product>limit:
            count+=1
            product*=rng.random()
    return count

def expected(d):
    k,a=d["kind"],d.get("a",0)
    if k=="discrete":
        return sum(v*w for v,w in zip(d["values"],d["weights"]))/sum(d["weights"])
    if k=="normal" and d["b"]:
        ratio=a/d["b"]
        return a*(1+erf(ratio/sqrt(2)))/2+d["b"]*exp(-ratio**2/2)/sqrt(2*pi)
    if k=="uniform":
        return (a+d["b"])/2
    if k=="triangular":
        return (a+d["b"]+d["c"])/3
    return a
