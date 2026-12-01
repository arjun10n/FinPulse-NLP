"""Financial NLP pipeline: entity linking, event classification, and FinBERT sentiment."""

import re
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification
from config import COMPANY_REGISTRY, EVENT_TAXONOMY


class FinancialNLPEngine:
    """Applies a pretrained financial sentiment model and transparent rule-based NLP."""

    def __init__(self, model_name="ProsusAI/finbert"):
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_name).to(self.device)
        self.model.eval()
        # Read labels from model metadata instead of relying on an assumed class order.
        self.id2label = {
            int(index): str(label).lower()
            for index, label in self.model.config.id2label.items()
        }

    @staticmethod
    def _alias_pattern(alias):
        """Match aliases on token boundaries while allowing flexible whitespace."""
        escaped = re.escape(alias.strip()).replace(r"\ ", r"\s+")
        return re.compile(rf"(?<!\w){escaped}(?!\w)", re.IGNORECASE)

    def extract_entities(self, text: str):
        """Link known company aliases to ticker symbols; return broad market if none match."""
        found = []
        for ticker, aliases in COMPANY_REGISTRY.items():
            if any(self._alias_pattern(alias).search(text) for alias in aliases):
                found.append(ticker)
        return found or ["BROAD_MARKET"]

    def detect_events(self, text: str):
        """Return all matching event categories and the exact text cues that triggered them."""
        matches = []
        for event, patterns in EVENT_TAXONOMY.items():
            cues = []
            for pattern in patterns:
                for found in re.finditer(pattern, text, re.IGNORECASE):
                    cue = found.group(0)
                    if cue.lower() not in {value.lower() for value in cues}:
                        cues.append(cue)
            if cues:
                matches.append({"category": event, "cues": cues})
        return matches or [{"category": "General Market Update", "cues": []}]

    def detect_event(self, text: str):
        """Compatibility helper returning the first category only."""
        return self.detect_events(text)[0]["category"]

    def score_sentiment(self, text: str):
        """Return sentiment, signed polarity, max-class confidence, and class probabilities."""
        inputs = self.tokenizer(
            text, padding=True, truncation=True, max_length=128, return_tensors="pt"
        ).to(self.device)
        with torch.no_grad():
            logits = self.model(**inputs).logits
            probs = torch.softmax(logits, dim=-1)[0].cpu().tolist()

        scores = {self.id2label.get(i, str(i)): float(prob) for i, prob in enumerate(probs)}
        positive = scores.get("positive", scores.get("bullish", 0.0))
        negative = scores.get("negative", scores.get("bearish", 0.0))
        polarity = round(positive - negative, 3)
        confidence = round(max(probs) * 100, 1)
        label = "Bullish" if polarity > 0.15 else "Bearish" if polarity < -0.15 else "Neutral"
        return label, polarity, confidence, {k: round(v, 4) for k, v in scores.items()}
