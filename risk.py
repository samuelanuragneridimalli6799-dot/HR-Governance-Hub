"""Rule-based AI-in-HR risk tiering. Rules are explicit and live in config.yaml."""
import yaml
from pathlib import Path

CONFIG = yaml.safe_load((Path(__file__).parent / "config.yaml").read_text())
TIER_ORDER = {"prohibited-review": 3, "high": 2, "limited": 1, "minimal": 0}


def assess(entry: dict) -> dict:
    """Return tier, reasons and missing controls for one use case."""
    reasons, tier = [], "minimal"

    if entry.get("emotion_inference"):
        return {
            "tier": "prohibited-review",
            "reasons": ["Infers emotions of employees: escalate to Legal before any use (workplace emotion recognition is restricted under the EU AI Act, with narrow medical/safety exceptions)."],
            "missing": [],
        }

    purpose_tier = CONFIG["purposes"].get(entry["purpose"], "minimal")
    if purpose_tier == "high":
        tier = "high"
        reasons.append(f"Purpose '{entry['purpose']}' falls in an employment-related high-risk area.")
    elif purpose_tier == "limited":
        tier = "limited"
        reasons.append("Employee-facing system: transparency duties apply.")

    infl = entry.get("influence", "")
    if infl in ("Recommends / ranks people", "Automated decision") and tier != "high":
        tier = "high"
        reasons.append(f"Influence level '{infl}' on individuals raises the tier to high.")
    if infl == "Automated decision":
        reasons.append("Fully automated decisions about people need a human override path.")

    if entry.get("special_category_data") and tier == "minimal":
        tier = "limited"
        reasons.append("Uses special-category data: raised from minimal to limited.")
    if not reasons:
        reasons.append("No people-affecting purpose or sensitive data detected.")

    required = CONFIG["controls_required"].get(tier, [])
    missing = [c for c in required if not entry.get(c)]
    return {"tier": tier, "reasons": reasons, "missing": missing}
