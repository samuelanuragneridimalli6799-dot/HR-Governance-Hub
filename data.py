"""Synthetic demo data, generated relative to today so overdue logic stays alive.
Fictional vendors, owners and entries only. No real organisation or employee data."""
import random
from datetime import date, timedelta
import pandas as pd
from risk import assess

CONTROLS = ["human_oversight", "bias_test", "dpia", "vendor_docs", "logging", "staff_consultation", "transparency_notice"]


def build_register() -> pd.DataFrame:
    rows = [
        # name, owner, vendor, purpose, influence, special, emotion, controls-in-place
        ("CV screening assistant", "Talent Acquisition", "Vendor A", "Recruitment & candidate screening", "Recommends / ranks people", False, False, ["human_oversight", "dpia", "vendor_docs", "logging", "staff_consultation"]),
        ("Interview scheduling bot", "Talent Acquisition", "Vendor B", "Task allocation / scheduling", "Assists a human", False, False, ["human_oversight", "bias_test", "dpia", "vendor_docs", "logging", "staff_consultation"]),
        ("Performance review summariser", "HR Business Partners", "Vendor C", "Promotion / performance evaluation", "Assists a human", False, False, ["human_oversight", "bias_test", "dpia", "vendor_docs", "logging", "staff_consultation"]),
        ("Attrition risk model", "People Analytics", "In-house", "Workforce monitoring", "Recommends / ranks people", False, False, ["human_oversight", "dpia", "vendor_docs", "logging"]),
        ("HR policy Q&A chatbot", "HR Operations", "Vendor D", "Employee Q&A chatbot", "No effect on individuals", False, False, ["transparency_notice", "dpia", "bias_test"]),
        ("Learning path recommender", "Learning & Development", "Vendor E", "Learning recommendations", "Assists a human", False, False, ["transparency_notice", "dpia", "bias_test"]),
        ("Job-ad drafting assistant", "Talent Acquisition", "Vendor F", "Drafting (job ads, comms, policies)", "No effect on individuals", False, False, []),
        ("Headcount dashboard (aggregate)", "People Analytics", "In-house", "Analytics & reporting (aggregate)", "No effect on individuals", False, False, []),
        ("Call-centre sentiment tracker", "Customer Ops", "Vendor G", "Workforce monitoring", "Assists a human", False, True, []),
        ("Absence pattern flagging", "HR Operations", "Vendor H", "Workforce monitoring", "Recommends / ranks people", True, False, ["human_oversight", "logging", "dpia"]),
    ]
    out = []
    for i, (n, o, v, p, infl, sp, emo, ctrls) in enumerate(rows, 1):
        e = {"id": f"AI-{i:03d}", "name": n, "owner": o, "vendor": v, "purpose": p, "influence": infl,
             "special_category_data": sp, "emotion_inference": emo}
        e.update({c: (c in ctrls) for c in CONTROLS})
        r = assess(e)
        e["tier"], e["missing"], e["reasons"] = r["tier"], r["missing"], r["reasons"]
        out.append(e)
    return pd.DataFrame(out)


def build_actions() -> pd.DataFrame:
    random.seed(7)
    today = date.today()
    areas = ["HR Governance & Compliance", "HR Program Delivery", "Org Development", "Strategy & Program Governance", "Employee Relations & HR Risk"]
    items = [
        ("Update data-retention schedule for candidate files", 0, "High", "closed", -40, -45),
        ("Close gaps found in leaver-process audit", 0, "Medium", "open", -9, None),
        ("Document approval path for new HR tools", 3, "Medium", "closed", -20, -22),
        ("Re-baseline transformation roadmap milestones", 1, "High", "open", 14, None),
        ("Run readiness survey for performance-cycle change", 2, "Low", "open", 30, None),
        ("Publish decision log for programme board", 3, "Medium", "closed", -15, -16),
        ("Review grievance-handling SLA breaches", 4, "High", "open", -3, None),
        ("Refresh manager guidance on investigations", 4, "Medium", "closed", -30, -33),
        ("Map owners for each HR policy", 0, "Medium", "open", 7, None),
        ("Align vendor SLAs with KPI definitions", 1, "Low", "closed", -25, -20),
        ("Schedule bias test for CV screening assistant", 0, "High", "open", -5, None),
        ("Agree council terms of reference", 3, "Medium", "closed", -50, -52),
    ]
    rows = []
    for i, (t, a, sev, st, due, closed) in enumerate(items, 1):
        rows.append({"id": f"GA-{i:03d}", "area": areas[a], "action": t, "severity": sev,
                     "owner": random.choice(["Programme Lead", "HRBP Lead", "HR Ops Lead", "Compliance Partner"]),
                     "due_date": today + timedelta(days=due), "status": st,
                     "closed_date": (today + timedelta(days=closed)) if closed is not None else None})
    return pd.DataFrame(rows)


def build_policies() -> pd.DataFrame:
    today = date.today()
    rows = [("Recruitment policy", "Talent Acquisition", -120), ("Remote work policy", "HR Operations", -300),
            ("Disciplinary procedure", "Employee Relations", -420), ("Data protection notice for staff", "Compliance", -200),
            ("AI use in HR guideline", "HR Governance", -60), ("Performance management policy", "HR Business Partners", -500),
            ("Whistleblowing procedure", "Compliance", -150), ("Leave policy", "HR Operations", -90)]
    return pd.DataFrame([{"policy": p, "owner": o, "last_review": today + timedelta(days=d),
                          "next_review": today + timedelta(days=d + 365)} for p, o, d in rows])
