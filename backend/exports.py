"""Exports constructed directly from run, scenario, and optimization results."""
import csv
import io
from .config import clock

def safe_cell(value):
    if isinstance(value,str) and value.startswith(("=","+","-","@","\t","\r")):
        return "'"+value
    return value

def csv_bytes(columns,rows):
    out=io.StringIO(newline="")
    writer=csv.writer(out)
    writer.writerow(columns)
    writer.writerows([safe_cell(v) for v in row] for row in rows)
    return out.getvalue().encode("utf-8-sig")

def metrics_rows(run):
    yield from run["metrics"].items()

def scenario_rows(scenarios):
    for item in scenarios:
        for label,stats in item["statistics"].items():
            interval=stats["ci95"] or [None,None]
            yield [item["name"],label,stats["n"],stats["mean"],stats["sd"],*interval]

def finance_xlsx(run):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment,Font,PatternFill
    book=Workbook()
    ws=book.active
    ws.title="Financial performance"
    ws.append(["Financial measure","Value","Unit"])
    units={"margin":"%","cost_per_order":"EGP / order","revenue_per_customer":"EGP / customer"}
    for key,value in metrics_rows(run):
        if key in units or any(x in key for x in ("cost","profit","sales","revenue","purchas","labor","sales",
                                                   "fuel","fees","pay","overtime","preparation","ingredients")):
            ws.append([key.replace("_"," ").capitalize(),value,units.get(key,"EGP")])
    ws.column_dimensions["A"].width=31
    ws.column_dimensions["B"].width=17
    ws.column_dimensions["C"].width=20
    ws.freeze_panes="A2"
    for cell in ws[1]:
        cell.fill=PatternFill("solid",fgColor="312720")
        cell.font=Font(bold=True,color="FFFFFF")
    for cell in list(ws.columns)[1][1:]:
        cell.number_format='#,##0.00'
        cell.alignment=Alignment(horizontal="right")
    out=io.BytesIO()
    book.save(out)
    return out.getvalue()

def event_rows(run):
    shift=clock(run["config"]["opening"])
    for event in run["events"]:
        seconds=round((shift+event["t"])*60)
        day,seconds=divmod(seconds,86400)
        hour,seconds=divmod(seconds,3600)
        minute,seconds=divmod(seconds,60)
        yield [event["t"],day,f"{hour:02}:{minute:02}:{seconds:02}",*[event.get(k) for k in
               ("type","order","employee","resource","state","message")]]

def report_pdf(run,scenarios,optimization):
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,KeepTogether
    from reportlab.graphics.shapes import Drawing,Line,PolyLine,String
    from xml.sax.saxutils import escape
    out=io.BytesIO()
    style=getSampleStyleSheet()
    style.add(ParagraphStyle(name="Lead",fontSize=11,leading=16,textColor=colors.HexColor("#594b41"),spaceAfter=12))
    m,c=run["metrics"],run["config"]
    def paragraph(s,n="BodyText"):
        return Paragraph(escape(str(s)),style[n])
    def table(rows,widths):
        t=Table(rows,colWidths=widths,repeatRows=1,hAlign="LEFT")
        t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#332820")),
            ("TEXTCOLOR",(0,0),(-1,0),colors.white),("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),
            ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.HexColor("#f6f0eb"),colors.white]),
            ("VALIGN",(0,0),(-1,-1),"TOP"),("BOTTOMPADDING",(0,0),(-1,-1),7),("TOPPADDING",(0,0),(-1,-1),7)]))
        return t
    def fmt(x):
        return f"{x:,.2f}" if x is not None else "N/A"
    blocks=[paragraph("Restaurant simulation report","Title"),
            paragraph(f"Operating window {c['opening']} to {c['closing']} | Seed {c['seed']} | {run['end']:.1f} simulated minutes","Lead"),
            paragraph("Model and configuration","Heading2"),
            paragraph(f"{c['arrival_mode'].title()} arrivals with a {c['demand_factor']:g} demand multiplier; {c['delivery_share']:.0%} delivery mix. "
                      f"FCFS queues. Inventory review: {c['stock_policy']}. Shortage response: {c['stock_response']}. "
                      f"Warm-up {c['warmup']} min. Drain after closing: {'enabled' if c['drain'] else 'disabled'}."),Spacer(1,7),
            table([["Resource","Count","Utilization"]]+[[k.capitalize(),v,f"{run['queues'][k]['utilization']:.1%}"]
                   for k,v in c["system"].items()],[160,125,170]),
            paragraph("Run results","Heading2"),
            table([["Measure","Observed value"]]+[[label,fmt(m[key])] for key,label in
                  [("arrivals","Orders arrived"),("completed","Orders completed"),("lost","Orders lost"),("pending","Orders pending"),
                   ("avg_wait","Mean wait (min)"),("avg_delivery","Mean outbound delivery (min)"),("revenue","Revenue (EGP)"),
                   ("total_cost","Total operating cost (EGP)"),("net_profit","Net profit (EGP)"),("margin","Profit margin (%)"),
                   ("purchasing_cash","Separate purchasing cash flow (EGP)")]], [270,185])]
    series=run["series"]
    if len(series)>1:
        graph=Drawing(455,125)
        left,base=48,23
        graph.add(Line(left,base,449,base,strokeColor=colors.grey))
        top=max(1,max(r["arrivals"] for r in series))
        xmax=max(1,series[-1]["t"])
        for k,color,x in [("arrivals","#ac492c",48),("completed","#356357",140)]:
            points=[]
            for row in series:
                points.extend([left+399*row["t"]/xmax,base+76*row[k]/top])
            graph.add(PolyLine(points,strokeColor=colors.HexColor(color),strokeWidth=1.6))
            graph.add(String(x,109,k.capitalize(),fillColor=colors.HexColor(color),fontSize=9))
        graph.add(String(10,91,str(top),fontSize=8))
        graph.add(String(28,20,"0",fontSize=8))
        graph.add(String(407,9,f"{xmax:.0f} min",fontSize=8))
        blocks.append(KeepTogether([paragraph("Order flow","Heading2"),graph]))
    blocks.append(paragraph("Scenario comparison and uncertainty","Heading2"))
    if scenarios:
        blocks.append(table([["Scenario","Profit (EGP)","95% interval (EGP)","Wait (min)"]]+[
            [paragraph(r["name"]),fmt(r["statistics"]["net_profit"]["mean"]),
             " to ".join(map(fmt,r["statistics"]["net_profit"]["ci95"] or [None,None])),
             fmt(r["statistics"]["avg_wait"]["mean"])] for r in scenarios],[140,90,150,75]))
    else:
        blocks.append(paragraph("A scenario comparison was not included in this export. Single-run results above are observations."))
    blocks.append(paragraph("Optimization and limitations","Heading2"))
    if optimization:
        blocks.append(paragraph(optimization["reason"]))
        if optimization.get("best"):
            winner=optimization["best"]
            stats=winner["statistics"]
            if winner["parameters"]:
                blocks.append(paragraph(", ".join(f"{k} = {v}" for k,v in winner["parameters"].items())))
            interval=stats["net_profit"]["ci95"] or [None,None]
            blocks.append(paragraph(f"Mean profit: EGP {fmt(stats['net_profit']['mean'])} "
                                    f"(95% interval EGP {fmt(interval[0])} to {fmt(interval[1])}). "
                                    f"Mean wait: {fmt(stats['avg_wait']['mean'])} min. "
                                    f"Completion: {stats['service_rate']['mean']:.1%}."))
    blocks.append(paragraph("Inputs are synthetic academic assumptions. Waiting-time averages use completed orders. "
                            "The model omits spoilage and unscheduled failures. Results depend on the chosen demand, cost and capacity assumptions."))
    def page(canvas,doc):
        canvas.setFillColor(colors.HexColor("#594b41"))
        canvas.setFont("Helvetica",9)
        canvas.drawString(70,36,"MISE / RESTAURANT OPERATIONS LAB")
        canvas.drawRightString(525,36,str(doc.page))
    SimpleDocTemplate(out,pagesize=A4,leftMargin=70,rightMargin=70,topMargin=44,bottomMargin=54,
                      title="Smart Restaurant Simulation Report").build(blocks,onFirstPage=page,onLaterPages=page)
    return out.getvalue()
