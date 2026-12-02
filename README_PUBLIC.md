# Project Aurelia - Public Web Demo

This is a deployment-ready **public demonstration** adapted from Aurelia 2.1. It uses fictional central-bank exercise data and does **not** make live AI calls. The Risk Advisor and Audit Program tabs generate **clearly labeled deterministic illustrative drafts**. Local Ollama is not required and is not connected to the public site.

## Publish on Streamlit Community Cloud

1. Create a GitHub account, then create a new **public** repository named e.g. `aurelia-web-demo`.
2. Upload all the files **inside this folder** to the repository **root**, including `app.py`, `core.py`, `csf.py`, `demo_ai.py`, `addon_ui21.py`, `extensions21.py`, `scenario_v2.py`, and `requirements.txt`. Keep `.streamlit/config.toml` in its subdirectory.
3. Go to https://share.streamlit.io/ and sign in with GitHub.
4. Choose **Create app**, select the repository, branch `main`, and set main file path to `app.py`.
5. Deploy. The public link will have a `streamlit.app` address.

## Important constraints

- **Do not upload institutional documents, confidential files, credentials or sensitive audit scenarios.** Only fictional/sample data should be used.
- Input is handled by the Streamlit cloud instance for the session; do not assume public hosting meets institutional data handling requirements.
- This is a demo without login, database or production hardening. Do not use for live institutional risk decisions.
- The current `auditor_notes` and scenario JSON are demo information; avoid real evidence or names.
- Cloud use does not connect to Ollama running at `localhost` on your PC. Use the private desktop edition for real **local** model processing. To enable actual AI online requires separate approved API hosting, access control, cost controls and data protection review.
- Streamlit cloud normally makes the repository source accessible if repository is public; no proprietary code or confidential configuration should be committed.

## Test locally before uploading

```
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Run the built-in tests using `python -m unittest discover -p 'test_*.py'` if desired.

This application uses NIST CSF 2.0 category labels as **illustrative planning tags**, not a normative mapping or audit conclusion.
