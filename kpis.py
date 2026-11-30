from datetime import date
import pandas as pd
from risk import CONFIG


def compute(register: pd.DataFrame, actions: pd.DataFrame, policies: pd.DataFrame) -> dict:
    today = date.today()
    closed = actions[actions.status == "closed"]
    on_time = (closed.closed_date <= closed.due_date).mean() if len(closed) else 0
    overdue = int(((actions.status != "closed") & (actions.due_date < today)).sum())
    high = register[register.tier == "high"]
    ready = (high.missing.apply(len) == 0).mean() if len(high) else 1
    ll = register[register.tier.isin(["high", "limited"])]
    bias = ll.bias_test.mean() if len(ll) else 1
    cur = ((pd.Series([(today - d).days for d in policies.last_review])) <= 365).mean()
    return {"actions_on_time": on_time, "overdue_open": overdue, "high_risk_ready": ready,
            "bias_evidence": bias, "policy_currency": cur}


def status(k: dict, vals: dict) -> str:
    v = vals[k["key"]]
    ok = v <= k["target"] if k.get("lower_is_better") else v >= k["target"]
    return "On target" if ok else "Off target"


def fmt(k: dict, v) -> str:
    return f"{int(v)}" if k["key"] == "overdue_open" else f"{v:.0%}"


def council_pack(register, actions, policies) -> str:
    vals = compute(register, actions, policies)
    today = date.today()
    L = [f"# HR Governance Council Pack", f"_{CONFIG['org_name']} | as of {today:%d %b %Y} | synthetic demo data_", "", "## 1. Headline KPIs", "",
         "| KPI | Value | Target | Status |", "|---|---|---|---|"]
    for k in CONFIG["kpis"]:
        t = f"{int(k['target'])}" if k["key"] == "overdue_open" else f"{k['target']:.0%}"
        L.append(f"| {k['name']} | {fmt(k, vals[k['key']])} | {t} | {status(k, vals)} |")
    L += ["", "## 2. Decisions needed from the council", ""]
    pr = register[register.tier == "prohibited-review"]
    for _, r in pr.iterrows():
        L.append(f"- **Stop-and-review:** {r['name']} ({r['id']}) infers employee emotions. Legal review before any further use.")
    for _, r in register[(register.tier == "high") & (register.missing.apply(len) > 0)].iterrows():
        gaps = ", ".join(CONFIG["control_labels"][c] for c in r.missing)
        L.append(f"- **High-risk gap:** {r['name']} ({r['id']}) is missing: {gaps}.")
    od = actions[(actions.status != "closed") & (actions.due_date < today)]
    for _, r in od.iterrows():
        L.append(f"- **Overdue ({(today - r.due_date).days} days):** {r.action} ({r.id}, {r.severity}, owner {r.owner}).")
    L += ["", "## 3. AI-in-HR register summary", ""]
    for t, n in register.tier.value_counts().items():
        L.append(f"- {t}: {n}")
    L += ["", "## 4. Policies due for review in the next 90 days", ""]
    soon = policies[policies.next_review <= today + pd.Timedelta(days=90).to_pytimedelta()]
    L += [f"- {r.policy} (owner {r.owner}, due {r.next_review:%d %b %Y})" for _, r in soon.iterrows()] or ["- None"]
    L += ["", "---", "_Indicative tiering for demonstration. Not legal advice._"]
    return "\n".join(L)
