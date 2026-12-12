"""Local REST service and static web host. Start with python -m backend.server."""
import argparse
import json
import sqlite3
from datetime import datetime,timezone
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs,urlsplit
from uuid import uuid4
from . import storage
from .config import DEFAULT,checked,presets
from .engine import Simulation
from .experiments import compare,experiments,optimize,queue_validation
from .simplex import plan
from .exports import csv_bytes,event_rows,finance_xlsx,metrics_rows,report_pdf,scenario_rows

ROOT=Path(__file__).resolve().parents[1]

class Handler(SimpleHTTPRequestHandler):
    def send_payload(self,data,content_type="application/json; charset=utf-8",status=200,filename=None):
        if not isinstance(data,bytes):
            data=json.dumps(data,ensure_ascii=False,allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type",content_type)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("X-Content-Type-Options","nosniff")
        if filename:
            self.send_header("Content-Disposition",f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed=urlsplit(self.path)
        path=parsed.path
        if path=="/api/defaults":
            self.send_payload(dict(default=DEFAULT,presets=presets()))
        elif path=="/api/saved":
            kind=parse_qs(parsed.query).get("kind",["configuration"])[0]
            self.send_payload(storage.list_items(kind))
        elif path.startswith("/api/"):
            self.send_payload({"error":"Unknown API endpoint."},status=404)
        else:
            self.directory=str(ROOT/"frontend")
            if path.startswith("/docs/"):
                target=(ROOT/path.lstrip("/")).resolve()
                if target.parent==ROOT/"docs" and target.is_file():
                    self.send_payload(target.read_bytes(),"text/plain; charset=utf-8")
                else:
                    self.send_error(404)
            else:
                super().do_GET()

    def do_POST(self):
        try:
            length=int(self.headers.get("Content-Length","0"))
            if not 0<length<=45_000_000:
                self.send_payload({"error":"Request body is empty or too large."},status=413)
                return
            if self.headers.get_content_type()!="application/json":
                self.send_payload({"error":"Expected an application/json request."},status=415)
                return
            body=json.loads(self.rfile.read(length))
            if not isinstance(body,dict):
                raise ValueError("Request body must be an object.")
            path=urlsplit(self.path).path
            if path=="/api/export":
                self.export(body)
                return
            self.send_payload(self.action(path,body))
        except FileNotFoundError as error:
            self.send_payload({"error":str(error)},status=404)
        except sqlite3.IntegrityError:
            self.send_payload({"error":"This name already exists. Choose another name or use Update."},status=409)
        except (ValueError,TypeError,KeyError,AttributeError,OverflowError) as error:
            self.send_payload({"error":str(error) or "Invalid request."},status=400)
        except ImportError:
            self.send_payload({"error":"Install requirements.txt to enable PDF and Excel exports."},status=503)
        except BrokenPipeError:
            return

    def action(self,path,b):
        if path=="/api/validate":
            return checked(b["config"])
        if path=="/api/run":
            result=Simulation(b["config"]).run()
            return self.archive("run",result)
        if path=="/api/replications":
            return self.archive("replications",experiments(b["config"]))
        if path=="/api/compare":
            return self.archive("comparison",compare(b["items"],b["config"],b.get("objective","profit")))
        if path=="/api/optimize":
            return self.archive("optimization",optimize(b["config"],b["request"]))
        if path=="/api/simplex":
            return plan(b["config"],b.get("budget"),b.get("minutes"))
        if path=="/api/queue-validation":
            return queue_validation(b["rate"],b["service"],b["servers"],b["seed"],b.get("duration",30000))
        if path=="/api/saved":
            name=b["name"].strip()
            if not 1<=len(name)<=100:
                raise ValueError("Configuration name must contain 1–100 characters.")
            return storage.save("configuration",name,checked(b["config"]),b.get("overwrite",False) is True)
        raise FileNotFoundError("Unknown API endpoint.")

    @staticmethod
    def archive(kind,result):
        if kind=="run":
            payload={k:result[k] for k in ("config","metrics","queues","end")}
        else:
            payload=result
        stamp=datetime.now(timezone.utc).isoformat(timespec="milliseconds")
        storage.save(kind,f"{stamp} {uuid4().hex[:8]}",payload)
        return result

    def export(self,b):
        run=b.get("run")
        kind=b["kind"]
        if kind=="metrics":
            content=csv_bytes(["measure","value"],metrics_rows(run))
        elif kind=="events":
            content=csv_bytes(["minute","day","clock","type","order","employee","resource","state","message"],event_rows(run))
        elif kind=="comparison":
            content=csv_bytes(["scenario","metric","n","mean","sd","ci95_low","ci95_high"],scenario_rows(b["scenarios"]))
        elif kind=="optimization":
            opt=b["optimization"]
            content=csv_bytes(["rank","parameters","employees","feasible","score","profit_egp","wait_min","profit_ci95_low","profit_ci95_high","violations"],
                ([i,json.dumps(r["parameters"]),r["employees"],r["feasible"],r["score"],
                  r["statistics"]["net_profit"]["mean"],r["statistics"]["avg_wait"]["mean"],
                  *(r["statistics"]["net_profit"]["ci95"] or [None,None]),", ".join(r["failures"])]
                 for i,r in enumerate(opt["candidates"],1)))
        elif kind=="excel":
            self.send_payload(finance_xlsx(run),"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                              filename="restaurant-finance.xlsx")
            return
        elif kind=="pdf":
            self.send_payload(report_pdf(run,b.get("scenarios"),b.get("optimization")),"application/pdf",
                              filename="restaurant-report.pdf")
            return
        else:
            raise ValueError("Unknown export format.")
        self.send_payload(content,"text/csv; charset=utf-8",filename=f"restaurant-{kind}.csv")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port",type=int,default=8000)
    parser.add_argument("--host",default="127.0.0.1")
    args=parser.parse_args()
    with ThreadingHTTPServer((args.host,args.port),Handler) as server:
        print(f"Restaurant simulation listening at http://{args.host}:{args.port}",flush=True)
        server.serve_forever()

if __name__=="__main__":
    main()

