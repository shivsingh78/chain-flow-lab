from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak,
    KeepTogether, HRFlowable
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "policy" / "Cold_Chain_SOP_Demo_v1.pdf"
OUT.parent.mkdir(parents=True, exist_ok=True)

NAVY = colors.HexColor("#17324D")
BLUE = colors.HexColor("#1F6E9C")
ICE = colors.HexColor("#EAF4F8")
PALE = colors.HexColor("#F3F6F8")
RED = colors.HexColor("#A33B32")
DARK = colors.HexColor("#24313A")

styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name="CoverTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=23, leading=28, alignment=TA_CENTER, textColor=NAVY, spaceAfter=8))
styles.add(ParagraphStyle(name="CoverSub", parent=styles["Normal"], fontName="Helvetica", fontSize=11, leading=16, alignment=TA_CENTER, textColor=BLUE))
styles.add(ParagraphStyle(name="H1x", parent=styles["Heading1"], fontName="Helvetica-Bold", fontSize=16, leading=20, textColor=NAVY, spaceBefore=8, spaceAfter=8))
styles.add(ParagraphStyle(name="H2x", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=11.5, leading=14, textColor=BLUE, spaceBefore=7, spaceAfter=5))
styles.add(ParagraphStyle(name="Bodyx", parent=styles["BodyText"], fontName="Helvetica", fontSize=9.2, leading=13.4, textColor=DARK, spaceAfter=6))
styles.add(ParagraphStyle(name="Smallx", parent=styles["BodyText"], fontName="Helvetica", fontSize=8, leading=11, textColor=DARK, spaceAfter=4))
styles.add(ParagraphStyle(name="Warn", parent=styles["BodyText"], fontName="Helvetica-Bold", fontSize=9, leading=13, textColor=RED, alignment=TA_LEFT))
styles.add(ParagraphStyle(name="WhiteHead", parent=styles["BodyText"], fontName="Helvetica-Bold", fontSize=8.5, leading=11, textColor=colors.white))
styles.add(ParagraphStyle(name="TableBody", parent=styles["BodyText"], fontName="Helvetica", fontSize=8, leading=10.5, textColor=DARK))

P = lambda text, style="Bodyx": Paragraph(text, styles[style])

def footer(canvas, doc):
    canvas.saveState()
    w, h = A4
    canvas.setStrokeColor(colors.HexColor("#D6E2E8"))
    canvas.setLineWidth(0.5)
    canvas.line(18*mm, 15*mm, w-18*mm, 15*mm)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor("#667782"))
    canvas.drawString(18*mm, 10*mm, "COLD CHAIN SOP - TRAINING DEMO ONLY - NOT AN APPROVED OPERATING STANDARD")
    canvas.drawRightString(w-18*mm, 10*mm, f"Page {doc.page}")
    canvas.restoreState()

def make_table(rows, widths, header=True):
    t = Table(rows, colWidths=widths, repeatRows=1 if header else 0, hAlign="LEFT")
    cmds = [
        ("VALIGN", (0,0), (-1,-1), "TOP"),
        ("GRID", (0,0), (-1,-1), 0.45, colors.HexColor("#D5E0E6")),
        ("LEFTPADDING", (0,0), (-1,-1), 6),
        ("RIGHTPADDING", (0,0), (-1,-1), 6),
        ("TOPPADDING", (0,0), (-1,-1), 5),
        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
    ]
    if header:
        cmds += [("BACKGROUND", (0,0), (-1,0), NAVY), ("TEXTCOLOR", (0,0), (-1,0), colors.white)]
        for r in range(1, len(rows)):
            if r % 2 == 0:
                cmds.append(("BACKGROUND", (0,r), (-1,r), PALE))
    t.setStyle(TableStyle(cmds))
    return t

story = []
# Cover page
story += [Spacer(1, 23*mm), P("COLD CHAIN LOGISTICS", "CoverSub"), Spacer(1, 5*mm), P("Temperature Control &<br/>Incident Escalation SOP", "CoverTitle"), Spacer(1, 4*mm), P("DEMONSTRATION DOCUMENT - VERSION 1.0", "CoverSub"), Spacer(1, 12*mm)]
meta = [
    [P("Document ID", "Smallx"), P("CC-SOP-DEMO-001", "Smallx")],
    [P("Version", "Smallx"), P("1.0 - Training sample", "Smallx")],
    [P("Prepared", "Smallx"), P("27 November 2026", "Smallx")],
    [P("Audience", "Smallx"), P("Dispatchers, control-tower operators, supervisors and QA trainees", "Smallx")],
    [P("Status", "Smallx"), P("Fictional learning material - not approved for operational use", "Smallx")],
]
t = Table(meta, colWidths=[39*mm, 112*mm], hAlign="CENTER")
t.setStyle(TableStyle([("BACKGROUND", (0,0), (0,-1), ICE), ("GRID", (0,0), (-1,-1), 0.5, colors.HexColor("#D5E0E6")), ("VALIGN", (0,0), (-1,-1), "TOP"), ("LEFTPADDING", (0,0), (-1,-1), 8), ("RIGHTPADDING", (0,0), (-1,-1), 8), ("TOPPADDING", (0,0), (-1,-1), 8), ("BOTTOMPADDING", (0,0), (-1,-1), 8)]))
story += [t, Spacer(1, 15*mm)]
warn = Table([[P("IMPORTANT TRAINING NOTICE", "Warn")], [P("This document is a fictional SOP created only to test document ingestion, vector retrieval, citations and agent tool routing. All thresholds, timings and escalation examples below are illustrative. They are NOT legal, regulatory, food-safety, customer, carrier or client-approved requirements. Never use these values to make a real cargo-release, product-disposition or safety decision. Obtain written approval from the company's Quality Assurance (QA) and food-safety owners before operational use.", "Bodyx")]], colWidths=[151*mm])
warn.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,-1), colors.HexColor("#FFF4F1")), ("BOX", (0,0), (-1,-1), 0.8, colors.HexColor("#D99A8E")), ("LEFTPADDING", (0,0), (-1,-1), 10), ("RIGHTPADDING", (0,0), (-1,-1), 10), ("TOPPADDING", (0,0), (-1,-1), 8), ("BOTTOMPADDING", (0,0), (-1,-1), 8)]))
story += [warn, Spacer(1, 12*mm), P("Purpose", "H2x"), P("Provide a consistent training workflow for checking cold-chain telemetry, documenting temperature exceptions, reviewing route deviations, and escalating potential shipment risks. The document is intentionally written in short sections so a retrieval-augmented generation (RAG) system can retrieve individual rules and cite their source page.", "Bodyx"), P("Scope", "H2x"), P("This sample covers refrigerated and frozen shipments during loading, transport and delivery. It does not replace product-specific specifications, validated packaging instructions, carrier contracts, local regulations, or the company's approved food-safety management system.", "Bodyx"), PageBreak()]

# Page 2: definitions and controls
story += [P("1. Roles, terms and operating controls", "H1x"), P("1.1 Roles", "H2x")]
role_rows = [[P("Role", "WhiteHead"), P("Training responsibility", "WhiteHead")], [P("Dispatcher", "TableBody"), P("Monitor shipment status, check data quality, contact the driver and record the first response.", "TableBody")], [P("Shift Supervisor", "TableBody"), P("Coordinate escalations, confirm route or equipment response, and involve QA when a potential product-quality issue exists.", "TableBody")], [P("Quality Assurance (QA)", "TableBody"), P("Assess product disposition and decide whether a shipment may be released, held, sampled or rejected under approved company policy.", "TableBody")], [P("Driver / Carrier", "TableBody"), P("Follow authorized instructions, protect the load, report equipment or route issues, and avoid making unapproved cargo-disposition decisions.", "TableBody")]]
story += [make_table(role_rows, [37*mm, 114*mm]), P("1.2 Key terms", "H2x")]
terms = [[P("Term", "WhiteHead"), P("Meaning in this training document", "WhiteHead")], [P("Temperature excursion", "TableBody"), P("A measured cargo temperature outside the illustrative product range for the stated duration.", "TableBody")], [P("ETA deviation", "TableBody"), P("Difference between the currently estimated arrival time and the planned arrival time.", "TableBody")], [P("Route deviation", "TableBody"), P("A location or movement pattern materially different from the approved route. GPS noise must be ruled out.", "TableBody")], [P("Current weather", "TableBody"), P("A weather observation for the queried coordinate and observation time. It is not historical weather for an older telemetry record.", "TableBody")], [P("Evidence timestamp", "TableBody"), P("The time associated with the original sensor, GPS or external weather observation. It must be shown with the value.", "TableBody")]]
story += [make_table(terms, [38*mm, 113*mm]), P("1.3 Illustrative temperature bands", "H2x")]
temp_rows = [[P("Cargo group", "WhiteHead"), P("Illustrative range", "WhiteHead"), P("Training note", "WhiteHead")], [P("Fresh / chilled perishables", "TableBody"), P("2 C to 8 C", "TableBody"), P("Example band for this demo only; product-specific requirements can differ.", "TableBody")], [P("Chilled dairy", "TableBody"), P("1 C to 5 C", "TableBody"), P("Example band for this demo only.", "TableBody")], [P("Frozen goods", "TableBody"), P("At or below -18 C", "TableBody"), P("Example band for this demo only.", "TableBody")]]
story += [make_table(temp_rows, [40*mm, 35*mm, 76*mm]), Spacer(1, 4*mm), P("A telemetry value is not automatically a verified product-core temperature. Check sensor calibration, sensor location, timestamp freshness and data quality before treating a reading as evidence of a product condition.", "Smallx"), PageBreak()]

# Page 3: workflow and escalation
story += [P("2. Exception handling and escalation", "H1x"), P("2.1 Initial verification", "H2x")]
for item in [
    "Confirm shipment ID, vehicle ID, sensor ID, cargo type and the latest observation timestamp.",
    "Check whether the reading is current, missing, duplicated, stale or outside the expected range because of a sensor fault.",
    "Compare the reading with the applicable approved product specification. In this demo only, use the illustrative band on page 2.",
    "Check door events, refrigeration-unit status, loading dwell time, GPS position and ETA deviation when those fields are available.",
    "Record the evidence and notify the appropriate role. Do not change the shipment record or release/hold status through the AI assistant."
]:
    story.append(P("• " + item, "Bodyx"))
story += [P("2.2 Tier 1 versus Tier 2 escalation", "H2x")]
esc = [
    [P("Level", "WhiteHead"), P("Illustrative trigger", "WhiteHead"), P("Expected response", "WhiteHead")],
    [P("Tier 1 - operational watch", "TableBody"), P("A single short-lived alert, a borderline reading, a possible GPS jump, or an ETA change that remains within the demo's lower-severity tolerance.", "TableBody"), P("Dispatcher validates sensor and timestamp, checks the load/equipment status, contacts the driver if needed, records the observation, and monitors the next reading.", "TableBody")],
    [P("Tier 2 - supervisor / QA escalation", "TableBody"), P("An out-of-range temperature persists for 15 minutes in this demo, repeats after corrective checks, the sensor is unavailable during a critical period, or ETA delay exceeds 60 minutes with a material risk to the cargo.", "TableBody"), P("Notify shift supervisor and QA promptly; preserve telemetry and event evidence; follow the approved product-specific hold and assessment process. Only authorized personnel decide cargo disposition.", "TableBody")],
]
story += [make_table(esc, [32*mm, 57*mm, 62*mm]), Spacer(1, 4*mm)]
notice = Table([[P("Threshold warning", "Warn")], [P("The 15-minute and 60-minute examples are fictional values inserted to make the AI/RAG exercise testable. A real company must define and approve triggers by product, packaging, sensor placement, equipment, route and applicable regulation.", "Bodyx")]], colWidths=[151*mm])
notice.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,-1), colors.HexColor("#FFF4F1")), ("BOX", (0,0), (-1,-1), 0.8, colors.HexColor("#D99A8E")), ("LEFTPADDING", (0,0), (-1,-1), 9), ("RIGHTPADDING", (0,0), (-1,-1), 9), ("TOPPADDING", (0,0), (-1,-1), 6), ("BOTTOMPADDING", (0,0), (-1,-1), 6)]))
story += [notice, P("2.3 Route and weather context", "H2x"), P("A GPS position that appears outside the planned corridor must first be checked for GPS noise, coordinate swaps and stale telemetry. For this demo, a deviation greater than 2 km for more than 10 minutes is a Tier 1 investigation trigger; escalate if the vehicle is stopped unexpectedly, the route is unsafe, or the delivery delay creates material cargo risk. These values are illustrative only.", "Bodyx"), P("Current weather can add context such as temperature, precipitation and wind at a returned coordinate. Record the provider and observation time. Current conditions must not be presented as the weather that existed when an old telemetry record was collected.", "Bodyx"), PageBreak()]

# Page 4 records and governance
story += [P("3. Corrective-action workflow and records", "H1x"), P("3.1 Training response sequence", "H2x")]
steps = [
    [P("Step", "WhiteHead"), P("Dispatcher / control-tower action", "WhiteHead")],
    [P("1. Detect", "TableBody"), P("Identify a potential temperature, GPS, ETA or equipment anomaly in the telemetry view.", "TableBody")],
    [P("2. Verify", "TableBody"), P("Confirm the timestamp, sensor status, cargo category, route and whether the signal is repeated or transient.", "TableBody")],
    [P("3. Classify", "TableBody"), P("Compare the evidence to the approved product rule. If uncertain, keep the case as an unverified alert and escalate to a supervisor/QA.", "TableBody")],
    [P("4. Respond", "TableBody"), P("Follow only an approved SOP action. Examples may include checking reefer settings, checking doors, requesting a new reading or contacting the carrier.", "TableBody")],
    [P("5. Record", "TableBody"), P("Record who observed the issue, data values and timestamps, rule/version used, tool/source references, notifications and outcome.", "TableBody")],
    [P("6. Close", "TableBody"), P("Close only when the responsible owner records a reason and any QA disposition. The AI assistant cannot approve cargo release.", "TableBody")],
]
story += [make_table(steps, [30*mm, 121*mm]), P("3.2 Minimum incident record", "H2x")]
record = [
    [P("Field", "WhiteHead"), P("Example / explanation", "WhiteHead")],
    [P("Incident and shipment ID", "TableBody"), P("Unique reference and shipment/vehicle identifier.", "TableBody")],
    [P("Observation evidence", "TableBody"), P("Temperature, latitude/longitude, ETA deviation, sensor identity and timestamp.", "TableBody")],
    [P("Rule and SOP", "TableBody"), P("Rule ID, threshold version, SOP filename, page/section and document version.", "TableBody")],
    [P("Decision trail", "TableBody"), P("Severity, user/role, time, notification, recommendation and human decision.", "TableBody")],
    [P("AI audit metadata", "TableBody"), P("Session ID, tools invoked, query/view identifier, model and prompt version. Do not store secrets.", "TableBody")],
]
story += [make_table(record, [43*mm, 108*mm]), P("3.3 AI assistant boundaries", "H2x"), P("The assistant may summarize readings, retrieve SOP passages, explain a rule, highlight uncertainty and recommend contacting a responsible person. It must not update raw telemetry, alter a shipment, change a route, approve cargo disposition, or claim that a human action has occurred. All operational decisions remain with authorized personnel.", "Bodyx"), Spacer(1, 2*mm), HRFlowable(width="100%", thickness=0.6, color=colors.HexColor("#C8D8E0")), Spacer(1, 3*mm), P("End of training document. Replace this fictional material with company-approved procedures and validated product-specific thresholds before operational use.", "Warn")]

doc = SimpleDocTemplate(
    str(OUT), pagesize=A4,
    rightMargin=19*mm, leftMargin=19*mm,
    topMargin=17*mm, bottomMargin=22*mm,
    title="Cold Chain Logistics - Demo Temperature Control and Incident Escalation SOP",
    author="Training Learning Lab",
    subject="Fictional SOP for RAG ingestion tests",
)
doc.build(story, onFirstPage=footer, onLaterPages=footer)
print(OUT)
