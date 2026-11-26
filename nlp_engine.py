"""
nlp_engine.py
Core NLP pipeline: Named Entity Recognition, Event Detection, and FinBERT Sentiment Scoring.
"""

import re
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification
from config import COMPANY_REGISTRY, EVENT_TAXONOMY

class FinancialNLPEngine:
    def __init__(self, model_name="ProsusAI/finbert"):
        print(f"Loading {model_name}...")
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_name).to(self.device)
        self.model.eval()
        self.labels = ["positive", "negative", "neutral"]

    def extract_entities(self, text: str):
        """
        Extracts recognized stock tickers based on keyword and alias pattern matching.
        Defaults to ['BROAD_MARKET'] if no specific company is mentioned.
        """
        detected = []
        for ticker, aliases in COMPANY_REGISTRY.items():
            pattern = r'\b(' + '|'.join(map(re.escape, aliases)) + r')\b'
            if re.search(pattern, text, re.IGNORECASE):
                detected.append(ticker)
        return detected if detected else ["BROAD_MARKET"]

    def detect_event(self, text: str):
        """
        Classifies financial headline into a domain-specific event category.
        """
        for event, patterns in EVENT_TAXONOMY.items():
            for p in patterns:
                if re.search(p, text, re.IGNORECASE):
                    return event
        return "General Market Update"

    def score_sentiment(self, text: str):
        """
        Performs FinBERT sequence classification.
        Returns:
            - sentiment_label: 'Bullish', 'Bearish', or 'Neutral'
            - polarity: Float in range [-1.0, 1.0] computed as P(Positive) - P(Negative)
            - confidence: Confidence percentage (0-100%)
        """
        inputs = self.tokenizer(
            text, 
            padding=True, 
            truncation=True, 
            max_length=128, 
            return_tensors="pt"
        ).to(self.device)

        with torch.no_grad():
            outputs = self.model(**inputs)
            probs = torch.nn.functional.softmax(outputs.logits, dim=-1)[0]

        # FinBERT class indices: 0 -> positive, 1 -> negative, 2 -> neutral
        p_pos = probs[0].item()
        p_neg = probs[1].item()
        p_neu = probs[2].item()

        # Continuous polarity calculation
        polarity = round(p_pos - p_neg, 3)
        confidence = round(max(p_pos, p_neg, p_neu) * 100, 1)

        if polarity > 0.15:
            sentiment_label = "Bullish"
        elif polarity < -0.15:
            sentiment_label = "Bearish"
        else:
            sentiment_label = "Neutral"

        return sentiment_label, polarity, confidence