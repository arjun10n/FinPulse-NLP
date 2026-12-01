# FinPulse NLP

Streamlit dashboard for financial headline sentiment, company alias linking, rule-based event classification, saved trend history, an offline demo feed, and a small sentiment evaluation set.

## Run locally

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
mkdir -p .cache/huggingface
HF_HOME="$PWD/.cache/huggingface" streamlit run app.py
```

The first run downloads the ProsusAI FinBERT model weights. Keep the terminal running while using the dashboard; open the local URL printed by Streamlit (normally `http://localhost:8501`). Choose 2-minute or 5-minute polling for normal use. The 15-second interval is for a short classroom demo. Model inference runs locally on CPU unless CUDA is available.

The app needs network access for RSS headlines and market quotes. If a provider is unavailable, the corresponding data is shown as unavailable. This project reports headline sentiment and is not investment advice.

Choose **Demo sample headlines** from the headline source control to present sample items offline; every card is marked DEMO ONLY. Use **Evaluate sentiment on the labeled sample** to calculate accuracy, per-class precision/recall/F1, macro-F1, and a confusion matrix for the bundled 18-headline set. The sample is a classroom check, not a generalization benchmark. Trend snapshots are stored in `data/finpulse_history.sqlite3` and separated by ticker and source.
