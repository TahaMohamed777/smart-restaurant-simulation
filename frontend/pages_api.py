"""Browser adapter for the standard Python simulation and export modules."""
import base64
import json
from backend.config import DEFAULT, checked, presets
from backend.engine import Simulation
from backend.experiments import compare, experiments, optimize, queue_validation
from backend.exports import csv_bytes, event_rows, finance_xlsx, metrics_rows, report_pdf, scenario_rows
from backend.simplex import plan


def operation(path, body):
    if path == "defaults":
        return dict(default=DEFAULT, presets=presets())
    if path == "validate":
        return checked(body["config"])
    if path == "run":
        return Simulation(body["config"]).run()
    if path == "replications":
        return experiments(body["config"])
    if path == "compare":
        return compare(body["items"], body["config"], body.get("objective", "profit"))
    if path == "optimize":
        return optimize(body["config"], body["request"])
    if path == "simplex":
        return plan(body["config"], body.get("budget"), body.get("minutes"))
    if path == "queue-validation":
        return queue_validation(body["rate"], body["service"], body["servers"], body["seed"], body.get("duration", 30000))
    raise ValueError("Unknown browser operation.")


async def export(body):
    kind = body["kind"]
    run = body.get("run")
    mime = "text/csv; charset=utf-8"
    filename = f"restaurant-{kind}.csv"
    if kind == "metrics":
        content = csv_bytes(["measure", "value"], metrics_rows(run))
    elif kind == "events":
        cols = ["minute","day","clock","type","order","employee","resource","state","message"]
        content = csv_bytes(cols, event_rows(run))
    elif kind == "comparison":
        cols = ["scenario","metric","n","mean","sd","ci95_low","ci95_high"]
        content = csv_bytes(cols, scenario_rows(body["scenarios"]))
    elif kind == "optimization":
        candidates = body["optimization"]["candidates"]
        cols = ["rank","parameters","employees","feasible","score","profit_egp","wait_min","profit_ci95_low","profit_ci95_high","violations"]
        rows = []
        for rank, entry in enumerate(candidates, 1):
            stats = entry["statistics"]
            profit = stats["net_profit"]
            lower, upper = profit["ci95"] or (None,None)
            rows.append([rank,json.dumps(entry["parameters"]),entry["employees"],entry["feasible"],entry["score"],
                         profit["mean"],stats["avg_wait"]["mean"],lower,upper,", ".join(entry["failures"])])
        content = csv_bytes(cols,rows)
    elif kind == "excel":
        await load_export_package("openpyxl")
        content = finance_xlsx(run)
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        filename = "restaurant-finance.xlsx"
    elif kind == "pdf":
        await load_export_package("reportlab")
        content = report_pdf(run,body.get("scenarios"),body.get("optimization"))
        mime = "application/pdf"
        filename = "restaurant-report.pdf"
    else:
        raise ValueError("Unknown export format.")
    return dict(base64=base64.b64encode(content).decode("ascii"),contentType=mime,filename=filename)


async def load_export_package(name):
    from importlib.util import find_spec
    if find_spec(name) is None:
        import micropip
        requirements = {"openpyxl":"openpyxl==3.1.5","reportlab":"reportlab==4.4.1"}
        await micropip.install(requirements[name])


async def execute(payload):
    request = json.loads(payload)
    path, body = request["path"], request.get("body")
    try:
        if path == "export":
            result = await export(body)
        else:
            result = {"value": operation(path, body)}
    except Exception as error:
        result = {"error": str(error)}
    return json.dumps(result,ensure_ascii=False,allow_nan=False)
