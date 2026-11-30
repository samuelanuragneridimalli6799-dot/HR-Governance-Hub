import os, json, urllib.request
from datetime import date, timedelta
import pandas as pd
import streamlit as st
from risk import CONFIG, assess, TIER_ORDER
import data, kpis, excel_io

st.set_page_config(page_title="HR Governance Hub", page_icon="🧭", layout="wide")
LABELS = CONFIG["control_labels"]
TIER_ICON = {"prohibited-review": "⛔ Stop & review", "high": "🔴 High", "limited": "🟠 Limited", "minimal": "🟢 Minimal"}

if "register" not in st.session_state:
    st.session_state.register = data.build_register()
    st.session_state.actions = data.build_actions()
    st.session_state.policies = data.build_policies()
reg, act, pol = st.session_state.register, st.session_state.actions, st.session_state.policies
vals = kpis.compute(reg, act, pol)

st.sidebar.title("🧭 HR Governance Hub")
st.sidebar.caption(CONFIG["org_name"])
NAMES = {"overview": "Overview", "register": "AI-in-HR Register", "intake": "New use case (risk check)",
         "tracker": "Governance Tracker", "council": "Council pack", "ask": "Ask the data",
         "data": "Your data & template"}
page = st.sidebar.radio("Module", [m for m in CONFIG["modules"]], format_func=lambda m: NAMES[m])
if st.session_state.get("source"):
    st.sidebar.success(f"Using uploaded file: {st.session_state.source}")
else:
    st.sidebar.caption("Using built-in demo data")
st.sidebar.info("Fictional vendors, owners and entries. Tiering rules are indicative and editable in config.yaml. Not legal advice.")


def kpi_cards():
    cols = st.columns(len(CONFIG["kpis"]))
    for c, k in zip(cols, CONFIG["kpis"]):
        s = kpis.status(k, vals)
        c.metric(k["name"], kpis.fmt(k, vals[k["key"]]), s, delta_color="normal" if s == "On target" else "inverse")
        with c.expander("Definition"):
            st.caption(k["definition"])


if page == "overview":
    st.title("HR Governance Hub")
    st.write("One place to see the HR governance rhythm: audit actions, policy currency, and every AI tool in use in HR with its risk tier.")
    kpi_cards()
    l, r = st.columns(2)
    l.subheader("AI uses by tier")
    l.bar_chart(reg.tier.value_counts())
    r.subheader("Needs attention")
    today = date.today()
    for _, x in reg[reg.tier == "prohibited-review"].iterrows():
        r.error(f"{x['name']}: stop & review")
    for _, x in reg[(reg.tier == "high") & (reg.missing.apply(len) > 0)].iterrows():
        r.warning(f"{x['name']}: {len(x.missing)} control(s) missing")
    for _, x in act[(act.status != "closed") & (act.due_date < today)].iterrows():
        r.warning(f"Overdue: {x.action}")

elif page == "register":
    st.title("AI-in-HR Use Register")
    f1, f2 = st.columns(2)
    tiers = f1.multiselect("Tier", list(TIER_ICON), default=list(TIER_ICON), format_func=TIER_ICON.get)
    owners = f2.multiselect("Owner", sorted(reg.owner.unique()), default=sorted(reg.owner.unique()))
    v = reg[reg.tier.isin(tiers) & reg.owner.isin(owners)].copy()
    v["Tier"] = v.tier.map(TIER_ICON)
    v["Gaps"] = v.missing.apply(len)
    st.dataframe(v[["id", "name", "owner", "vendor", "purpose", "influence", "Tier", "Gaps"]], hide_index=True, width="stretch")
    pick = st.selectbox("Open an entry", v.id.tolist(), format_func=lambda i: f"{i}  {reg.set_index('id').loc[i, 'name']}")
    if pick:
        e = reg.set_index("id").loc[pick]
        st.subheader(f"{e['name']}  |  {TIER_ICON[e.tier]}")
        st.write("**Why this tier**")
        for rsn in e.reasons:
            st.write(f"- {rsn}")
        req = CONFIG["controls_required"].get(e.tier, [])
        if req:
            st.write("**Required controls**")
            for c in req:
                st.write(("✅ " if e[c] else "❌ ") + LABELS[c])

elif page == "intake":
    st.title("New AI use case: risk check")
    st.caption("Answer eight questions. The tier and the controls you need appear instantly.")
    with st.form("intake"):
        name = st.text_input("Tool / use case name")
        c1, c2 = st.columns(2)
        owner = c1.text_input("Owning team", "HR Operations")
        vendor = c2.text_input("Vendor (or In-house)", "In-house")
        purpose = st.selectbox("Purpose", list(CONFIG["purposes"]))
        infl = st.selectbox("Influence on individuals", CONFIG["decision_influence"])
        c3, c4 = st.columns(2)
        sp = c3.checkbox("Uses special-category data (health, union, etc.)")
        emo = c4.checkbox("Infers emotions or mood of employees")
        st.write("Controls already in place")
        cc = st.columns(3)
        have = {c: cc[i % 3].checkbox(LABELS[c]) for i, c in enumerate(data.CONTROLS)}
        go = st.form_submit_button("Assess risk")
    if go and name:
        e = {"purpose": purpose, "influence": infl, "special_category_data": sp, "emotion_inference": emo, **have}
        r = assess(e)
        st.subheader(TIER_ICON[r["tier"]])
        for rsn in r["reasons"]:
            st.write(f"- {rsn}")
        if r["missing"]:
            st.warning("Missing before go-live: " + "; ".join(LABELS[c] for c in r["missing"]))
        elif r["tier"] != "prohibited-review":
            st.success("All required controls are in place for this tier.")
        row = {"id": f"AI-{len(reg) + 1:03d}", "name": name, "owner": owner, "vendor": vendor, "purpose": purpose,
               "influence": infl, "special_category_data": sp, "emotion_inference": emo, **have,
               "tier": r["tier"], "missing": r["missing"], "reasons": r["reasons"]}
        st.session_state.register = pd.concat([reg, pd.DataFrame([row])], ignore_index=True)
        st.caption("Added to the register for this session (demo data is not persisted).")
        url = os.environ.get("N8N_WEBHOOK_URL", "")
        if not url:
            try:
                url = st.secrets.get("N8N_WEBHOOK_URL", "")
            except Exception:
                url = ""
        if url:
            try:
                rq = urllib.request.Request(url, data=json.dumps(row, default=str).encode(), headers={"Content-Type": "application/json"})
                st.success(f"Sent to n8n. Reply: {urllib.request.urlopen(rq, timeout=10).read().decode()[:300]}")
            except Exception as ex:
                st.error(f"n8n webhook failed: {ex}")
        else:
            st.caption("Set N8N_WEBHOOK_URL to route new entries through the n8n workflow.")

elif page == "tracker":
    st.title("Governance Tracker")
    kpi_cards()
    t1, t2, t3 = st.tabs(["Audit & corrective actions", "Policy register", "By area"])
    with t1:
        c1, c2 = st.columns(2)
        stt = c1.multiselect("Status", ["open", "closed"], default=["open", "closed"])
        sev = c2.multiselect("Severity", ["High", "Medium", "Low"], default=["High", "Medium", "Low"])
        a = act[act.status.isin(stt) & act.severity.isin(sev)].copy()
        today = date.today()
        a["overdue"] = (a.status != "closed") & (a.due_date < today)
        st.dataframe(a[["id", "area", "action", "severity", "owner", "due_date", "status", "overdue"]], hide_index=True, width="stretch")
        with st.expander("Log a new action"):
            with st.form("newact"):
                t = st.text_input("Action")
                ar = st.selectbox("Area", CONFIG["areas"])
                sv = st.selectbox("Severity", ["High", "Medium", "Low"])
                ow = st.text_input("Owner", "Programme Lead")
                dd = st.date_input("Due", date.today() + timedelta(days=30))
                if st.form_submit_button("Add") and t:
                    n = pd.DataFrame([{"id": f"GA-{len(act) + 1:03d}", "area": ar, "action": t, "severity": sv, "owner": ow,
                                       "due_date": dd, "status": "open", "closed_date": None}])
                    st.session_state.actions = pd.concat([act, n], ignore_index=True)
                    st.rerun()
    with t2:
        p = pol.copy()
        p["days_since_review"] = [(date.today() - d).days for d in p.last_review]
        p["status"] = ["Review due" if x > 365 - 90 else "Current" for x in p.days_since_review]
        st.dataframe(p, hide_index=True, width="stretch")
    with t3:
        g = act.assign(open_=(act.status != "closed")).groupby("area").agg(total=("id", "count"), open=("open_", "sum"))
        st.bar_chart(g)

elif page == "council":
    st.title("Council pack")
    st.caption("One click turns the live data into the monthly governance council pack.")
    md = kpis.council_pack(reg, act, pol)
    st.markdown(md)
    st.download_button("Download as Markdown", md, file_name=f"council_pack_{date.today():%Y%m%d}.md")

elif page == "ask":
    st.title("Ask the data")
    st.caption("Rule-based questions over the register and tracker (no external AI service, so every answer is traceable).")
    q = st.selectbox("Question", [
        "Which high-risk AI uses are missing controls?", "Which actions are overdue?",
        "Which AI uses have no bias evidence?", "Which AI uses infer emotions?",
        "Which owners hold the most open actions?", "Which policies need review soon?"])
    today = date.today()
    if q.startswith("Which high-risk"):
        out = reg[(reg.tier == "high") & (reg.missing.apply(len) > 0)].assign(missing_controls=lambda d: d.missing.apply(lambda m: ", ".join(LABELS[c] for c in m)))[["id", "name", "owner", "missing_controls"]]
    elif q.startswith("Which actions"):
        out = act[(act.status != "closed") & (act.due_date < today)][["id", "action", "severity", "owner", "due_date"]]
    elif q.startswith("Which AI uses have"):
        out = reg[reg.tier.isin(["high", "limited"]) & ~reg.bias_test][["id", "name", "owner", "tier"]]
    elif q.startswith("Which AI uses infer"):
        out = reg[reg.emotion_inference][["id", "name", "owner", "tier"]]
    elif q.startswith("Which owners"):
        out = act[act.status != "closed"].groupby("owner").size().rename("open_actions").reset_index().sort_values("open_actions", ascending=False)
    else:
        out = pol[pol.next_review <= today + timedelta(days=120)][["policy", "owner", "next_review"]]
    if len(out):
        st.dataframe(out, hide_index=True, width="stretch")
    else:
        st.success("Nothing found.")

elif page == "data":
    st.title("Your data & template")
    st.caption("Download the template, fill it in, upload it, and every page recalculates on your data. Files are processed in this session only and are not stored.")
    st.warning("Use fictional or anonymised data only. Do not upload personal data about real employees.")
    t1, t2, t3 = st.tabs(["1. Template", "2. Upload your file", "3. Format reference"])
    with t1:
        try:
            with open("HR_Governance_Hub_Template.xlsx", "rb") as fh:
                st.download_button("Download Excel template", fh.read(), file_name="HR_Governance_Hub_Template.xlsx",
                                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        except FileNotFoundError:
            st.error("Template file not found in the app folder.")
        st.write("The template has three data sheets (**AI_Register**, **Governance_Actions**, **Policies**), a **Lists** sheet that feeds the dropdowns, and a README. Blue cells are inputs; black cells are formulas.")
    with t2:
        up = st.file_uploader("Upload an .xlsx file in the template format", type=["xlsx"])
        if up is not None:
            r2, a2, p2, errs = excel_io.load(up)
            if errs:
                st.error("The file could not be loaded. Fix these points and upload again:")
                for e in errs:
                    st.write(f"- {e}")
            else:
                st.success(f"Loaded {len(r2)} AI uses, {len(a2)} actions and {len(p2)} policies.")
                st.dataframe(r2[["id", "name", "owner", "purpose", "tier"]], hide_index=True, width="stretch")
                if st.button("Use this data across the app"):
                    st.session_state.register, st.session_state.actions, st.session_state.policies = r2, a2, p2
                    st.session_state.source = up.name
                    st.rerun()
        if st.session_state.get("source") and st.button("Reset to demo data"):
            st.session_state.pop("source")
            st.session_state.register = data.build_register()
            st.session_state.actions = data.build_actions()
            st.session_state.policies = data.build_policies()
            st.rerun()
    with t3:
        st.write("Sheet and column names must match exactly. Extra columns and the Lists/README sheets are ignored.")
        for sh, rows in excel_io.SPEC.items():
            st.subheader(sh)
            st.dataframe(pd.DataFrame(rows, columns=["Column", "Type", "What goes in it", "Required"]), hide_index=True, width="stretch")
        st.caption("Risk tiers are calculated by the app from purpose, influence and the TRUE/FALSE columns using the rules in config.yaml.")
