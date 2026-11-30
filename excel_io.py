"""Load and validate a user-supplied Excel file against the template format."""
import pandas as pd
from risk import CONFIG, assess

CONTROLS = ["human_oversight", "bias_test", "dpia", "vendor_docs", "logging", "staff_consultation", "transparency_notice"]
REG_COLS = ["id", "name", "owner", "vendor", "purpose", "influence", "special_category_data", "emotion_inference"] + CONTROLS
ACT_COLS = ["id", "area", "action", "severity", "owner", "due_date", "status", "closed_date"]
POL_COLS = ["policy", "owner", "last_review", "next_review"]
SEVERITIES, STATUSES = ["High", "Medium", "Low"], ["open", "closed"]
MAX_ROWS = 2000

# What the "format" section shows
SPEC = {
    "AI_Register": [
        ("id", "Text", "Unique ID, e.g. AI-001", True), ("name", "Text", "Tool or use case name", True),
        ("owner", "Text", "Owning team", True), ("vendor", "Text", "Vendor or In-house", True),
        ("purpose", "List", "One of: " + "; ".join(CONFIG["purposes"]), True),
        ("influence", "List", "One of: " + "; ".join(CONFIG["decision_influence"]), True),
        ("special_category_data", "TRUE/FALSE", "Uses special-category data", True),
        ("emotion_inference", "TRUE/FALSE", "Infers employee emotions", True),
    ] + [(c, "TRUE/FALSE", CONFIG["control_labels"][c], True) for c in CONTROLS],
    "Governance_Actions": [
        ("id", "Text", "Unique ID, e.g. GA-001", True), ("area", "Text", "Governance area (free text)", True),
        ("action", "Text", "What must be done", True), ("severity", "List", "High, Medium or Low", True),
        ("owner", "Text", "Person or team accountable", True), ("due_date", "Date", "yyyy-mm-dd", True),
        ("status", "List", "open or closed", True), ("closed_date", "Date", "Required when status is closed", False),
    ],
    "Policies": [
        ("policy", "Text", "Policy name", True), ("owner", "Text", "Policy owner", True),
        ("last_review", "Date", "yyyy-mm-dd", True), ("next_review", "Date", "Optional: defaults to last_review + 365 days", False),
    ],
}


def _bool(v):
    if isinstance(v, str):
        return v.strip().lower() in ("true", "yes", "y", "1")
    if pd.isna(v):
        return False
    return bool(v)


def _read(xl, sheet, cols, required, errors):
    if sheet not in xl.sheet_names:
        errors.append(f"Sheet '{sheet}' is missing.")
        return None
    df = xl.parse(sheet)
    df.columns = [str(c).strip() for c in df.columns]
    miss = [c for c in required if c not in df.columns]
    if miss:
        errors.append(f"Sheet '{sheet}' is missing columns: {', '.join(miss)}.")
        return None
    df = df.dropna(how="all")
    if len(df) > MAX_ROWS:
        errors.append(f"Sheet '{sheet}' has {len(df)} rows; the limit is {MAX_ROWS}.")
        return None
    return df


def _dates(df, col, sheet, errors, required=True):
    parsed = pd.to_datetime(df[col], errors="coerce")
    bad = df.index[parsed.isna() & (df[col].notna() if not required else True)]
    if len(bad):
        errors.append(f"{sheet}: invalid or missing {col} in rows {', '.join(str(i + 2) for i in bad[:8])}.")
    return parsed.dt.date.where(parsed.notna(), None)


def load(file):
    """Return (register, actions, policies, errors). Data frames are None if any error."""
    errors = []
    try:
        xl = pd.ExcelFile(file)
    except Exception as ex:
        return None, None, None, [f"Could not open the file as Excel: {ex}"]

    reg = _read(xl, "AI_Register", REG_COLS, REG_COLS, errors)
    act = _read(xl, "Governance_Actions", ACT_COLS, [c for c in ACT_COLS if c != "closed_date"], errors)
    pol = _read(xl, "Policies", POL_COLS, ["policy", "owner", "last_review"], errors)
    if errors:
        return None, None, None, errors

    # --- register
    reg = reg[REG_COLS].copy()
    for c in ["id", "name", "owner", "vendor", "purpose", "influence"]:
        reg[c] = reg[c].astype(str).str.strip()
    for c in ["special_category_data", "emotion_inference"] + CONTROLS:
        reg[c] = reg[c].apply(_bool)
    if reg.id.duplicated().any():
        errors.append(f"AI_Register: duplicate ids: {', '.join(reg.id[reg.id.duplicated()].unique()[:5])}.")
    badp = reg.index[~reg.purpose.isin(CONFIG["purposes"])]
    if len(badp):
        errors.append(f"AI_Register: purpose not in the allowed list in rows {', '.join(str(i + 2) for i in badp[:8])} (see the Lists sheet).")
    badi = reg.index[~reg.influence.isin(CONFIG["decision_influence"])]
    if len(badi):
        errors.append(f"AI_Register: influence not in the allowed list in rows {', '.join(str(i + 2) for i in badi[:8])}.")

    # --- actions
    act = act.copy()
    if "closed_date" not in act.columns:
        act["closed_date"] = None
    act = act[ACT_COLS]
    act["status"] = act.status.astype(str).str.strip().str.lower()
    act["severity"] = act.severity.astype(str).str.strip().str.title()
    for c in ["id", "area", "action", "owner"]:
        act[c] = act[c].astype(str).str.strip()
    if act.id.duplicated().any():
        errors.append("Governance_Actions: duplicate ids.")
    if (~act.status.isin(STATUSES)).any():
        errors.append("Governance_Actions: status must be 'open' or 'closed'.")
    if (~act.severity.isin(SEVERITIES)).any():
        errors.append("Governance_Actions: severity must be High, Medium or Low.")
    act["due_date"] = _dates(act, "due_date", "Governance_Actions", errors)
    cd = pd.to_datetime(act.closed_date, errors="coerce")
    miss = act.index[(act.status == "closed") & cd.isna()]
    if len(miss):
        errors.append(f"Governance_Actions: closed actions need a closed_date (rows {', '.join(str(i + 2) for i in miss[:8])}).")
    act["closed_date"] = cd.dt.date.where(cd.notna() & (act.status == "closed"), None)

    # --- policies
    pol = pol.copy()
    for c in ["policy", "owner"]:
        pol[c] = pol[c].astype(str).str.strip()
    pol["last_review"] = _dates(pol, "last_review", "Policies", errors)
    if errors:
        return None, None, None, errors
    pol["next_review"] = [d + pd.Timedelta(days=365).to_pytimedelta() for d in pol.last_review]
    pol = pol[["policy", "owner", "last_review", "next_review"]]

    # --- risk tiers
    tiers = [assess(r) for r in reg.to_dict("records")]
    reg["tier"] = [t["tier"] for t in tiers]
    reg["missing"] = [t["missing"] for t in tiers]
    reg["reasons"] = [t["reasons"] for t in tiers]
    return reg.reset_index(drop=True), act.reset_index(drop=True), pol.reset_index(drop=True), []
