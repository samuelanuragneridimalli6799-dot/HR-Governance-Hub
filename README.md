# HR Governance Hub (demo)

A working demo of two things an HR governance function needs, built on **fully synthetic data** (fictional vendors, owners and entries; no real organisation or employee data):

1. **AI-in-HR Use Register** with an instant risk check for every new AI use case (tier, why, and which controls are missing).
2. **HR Governance Tracker**: audit and corrective actions, policy review currency, and KPIs with written definitions.

Plus a one-click **Council pack** (monthly governance summary) and a rule-based **Ask the data** box, and an **n8n workflow** that routes new use cases.

## Run locally
```
pip install -r requirements.txt
streamlit run app.py
```

## Deploy (free)
Push this folder to a GitHub repo, then create the app on share.streamlit.io with `app.py` as the entry point.

## n8n workflow
1. In n8n: Workflows > Import from file > `n8n/ai_use_intake_workflow.json`.
2. Activate it and copy the **Production URL** of the "Intake webhook" node.
3. Set `N8N_WEBHOOK_URL` as an environment variable (local) or in Streamlit secrets (`N8N_WEBHOOK_URL = "https://..."`).
4. Submit a use case on the "New use case" page: the app shows the n8n reply (route and message).
Add Slack/Email and Google Sheets/Notion nodes after the routing step with your own credentials.

## How it is built to flex
- Tiering rules, required controls, KPI definitions and areas live in `config.yaml`. Change them without touching code.
- The n8n Code node uses the same rules as `risk.py` (checked against each other on test cases).
- Modules can be switched on or off in `config.yaml > modules`.

## Honest limits
- Demo data is not persisted between sessions.
- Risk tiers are indicative and based on how the EU AI Act treats employment-related AI. Verify against the current text and application dates. This is not legal advice.
- "Ask the data" is rule-based on purpose (no external AI service), so every answer is traceable.
