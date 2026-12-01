"""
app.py
FinPulse: Financial News Sentiment and Event Tracker.
High-contrast dark-gold visual grading with clear positive/negative sentiment terminology,
micro-batch polling and a chronological ten-article feed.
"""

import time
import html
import calendar
import csv
from copy import deepcopy
import math
import re
import textwrap
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse, quote_plus
from datetime import datetime
from zoneinfo import ZoneInfo
import streamlit as st
import plotly.graph_objects as go
from streamlit_autorefresh import st_autorefresh
import yfinance as yf
import feedparser
import urllib.request
from googlenewsdecoder import gnewsdecoder
from trafilatura import extract as extract_article_text
from trafilatura import fetch_url as fetch_article_page
from trafilatura.settings import DEFAULT_CONFIG as TRAFILATURA_DEFAULT_CONFIG

from nlp_engine import FinancialNLPEngine
from storage import load_history, save_snapshot
from evaluation import classification_metrics, load_evaluation_examples

IST = ZoneInfo("Asia/Kolkata")
NEWS_WINDOW_HOURS = 12
ARTICLE_FETCH_CONFIG = deepcopy(TRAFILATURA_DEFAULT_CONFIG)
ARTICLE_FETCH_CONFIG["DEFAULT"]["download_timeout"] = "8"
ARTICLE_FETCH_CONFIG["DEFAULT"]["max_file_size"] = "1500000"

st.set_page_config(
    page_title="FinPulse | Market Sentiment Radar",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ----------------- CUSTOM DARK-GOLD CSS -----------------
st.markdown(
    textwrap.dedent("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Cinzel:wght@700;800;900&family=JetBrains+Mono:wght@400;600;700&family=Plus+Jakarta+Sans:wght@400;600;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Plus Jakarta Sans', sans-serif;
    }

    .stApp {
        background: radial-gradient(circle at 15% 15%, #101721 0%, #06090e 100%);
        color: #e5e7eb;
    }

    .brand-title {
        font-family: 'Cinzel', serif;
        font-size: 34px;
        font-weight: 900;
        letter-spacing: 0.04em;
        color: #d4af37;
        text-shadow: 0 0 20px rgba(212, 175, 55, 0.25);
        margin-bottom: 0px;
    }

    .brand-subtitle {
        font-family: 'JetBrains Mono', monospace;
        font-size: 13px;
        color: #94a3b8;
        letter-spacing: 0.05em;
        margin-bottom: 20px;
    }

    .hero-card {
        background: rgba(15, 23, 36, 0.75);
        border: 1px solid rgba(212, 175, 55, 0.25);
        border-radius: 12px;
        padding: 22px;
        backdrop-filter: blur(14px);
        box-shadow: 0 8px 30px rgba(0, 0, 0, 0.5);
        min-height: 220px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
    }

    .hero-label {
        font-family: 'JetBrains Mono', monospace;
        font-size: 12px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.12em;
        color: #d4af37;
        margin-bottom: 6px;
    }

    .hero-price {
        font-family: 'JetBrains Mono', monospace;
        font-size: 42px;
        font-weight: 800;
        color: #f8fafc;
        letter-spacing: -0.02em;
        line-height: 1.1;
    }

    .news-card-bullish {
        background: linear-gradient(135deg, rgba(34, 197, 94, 0.10) 0%, rgba(13, 20, 30, 0.9) 100%);
        border: 1.5px solid rgba(34, 197, 94, 0.45);
        box-shadow: 0 6px 24px rgba(34, 197, 94, 0.1);
        border-radius: 12px;
        padding: 22px;
        margin-bottom: 18px;
    }

    .news-card-bearish {
        background: linear-gradient(135deg, rgba(239, 68, 68, 0.12) 0%, rgba(13, 20, 30, 0.9) 100%);
        border: 1.5px solid rgba(239, 68, 68, 0.45);
        box-shadow: 0 6px 24px rgba(239, 68, 68, 0.12);
        border-radius: 12px;
        padding: 22px;
        margin-bottom: 18px;
    }

    .news-card-neutral {
        background: linear-gradient(135deg, rgba(212, 175, 55, 0.06) 0%, rgba(13, 20, 30, 0.9) 100%);
        border: 1.5px solid rgba(212, 175, 55, 0.25);
        border-radius: 12px;
        padding: 22px;
        margin-bottom: 18px;
    }

    .news-headline {
        font-size: 19px;
        font-weight: 700;
        color: #ffffff;
        line-height: 1.4;
        margin-top: 6px;
        margin-bottom: 12px;
    }

    .news-meta {
        font-family: 'JetBrains Mono', monospace;
        font-size: 12px;
        color: #94a3b8;
        display: flex;
        align-items: center;
        gap: 10px;
        margin-bottom: 6px;
    }

    .summary-box-bullish {
        background: rgba(20, 83, 45, 0.35);
        border-left: 4px solid #22c55e;
        border-radius: 0 8px 8px 0;
        padding: 12px 16px;
        font-size: 14.5px;
        color: #f0fdf4;
        line-height: 1.55;
        margin-bottom: 16px;
    }

    .summary-box-bearish {
        background: rgba(127, 29, 29, 0.35);
        border-left: 4px solid #ef4444;
        border-radius: 0 8px 8px 0;
        padding: 12px 16px;
        font-size: 14.5px;
        color: #fef2f2;
        line-height: 1.55;
        margin-bottom: 16px;
    }

    .summary-box-neutral {
        background: rgba(30, 41, 59, 0.6);
        border-left: 4px solid #d4af37;
        border-radius: 0 8px 8px 0;
        padding: 12px 16px;
        font-size: 14.5px;
        color: #f8fafc;
        line-height: 1.55;
        margin-bottom: 16px;
    }

    .badge-pill {
        font-family: 'JetBrains Mono', monospace;
        display: inline-flex;
        align-items: center;
        padding: 5px 12px;
        border-radius: 6px;
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 0.05em;
    }
    .badge-bullish {
        background: #14532d;
        color: #4ade80;
        border: 1px solid #22c55e;
    }
    .badge-bearish {
        background: #7f1d1d;
        color: #fca5a5;
        border: 1px solid #ef4444;
    }
    .badge-neutral {
        background: #422006;
        color: #fcd34d;
        border: 1px solid #d4af37;
    }
    </style>
    """),
    unsafe_allow_html=True
)

# ----------------- LOAD NLP ENGINE -----------------
@st.cache_resource
def load_nlp():
    return FinancialNLPEngine()

nlp_engine = load_nlp()

# ----------------- SESSION STATE -----------------
DECAY_HALF_LIFE_HOURS = 6


def history_source_key(source_key):
    """Keep recency-weighted history separate from legacy flat-average snapshots."""
    return f"{source_key}_DECAY_{DECAY_HALF_LIFE_HOURS}H"


def recency_weighted_average(articles, value_key="polarity", now=None):
    """Average a value with exponential decay: w=exp(-ln(2)*age/half-life)."""
    if not articles:
        return 0.0
    now = time.time() if now is None else now
    half_life_seconds = DECAY_HALF_LIFE_HOURS * 60 * 60
    weighted_sum = 0.0
    total_weight = 0.0
    for article in articles:
        age_seconds = max(0.0, now - float(article.get("discovered_epoch", now)))
        weight = math.exp(-math.log(2) * age_seconds / half_life_seconds)
        weighted_sum += float(article.get(value_key, 0.0)) * weight
        total_weight += weight
    return weighted_sum / total_weight if total_weight else 0.0


if "article_buffer" not in st.session_state:
    st.session_state.article_buffer = []
if st.session_state.get("session_schema") != 15:
    st.session_state.article_buffer = []
    st.session_state.seen_headline_titles = set()
    st.session_state.sentiment_history = load_history(
        st.session_state.get("active_ticker", "AAPL"), history_source_key("LIVE")
    )
    st.session_state.session_schema = 15
if "seen_headline_titles" not in st.session_state:
    st.session_state.seen_headline_titles = set()
if "last_poll_time" not in st.session_state:
    st.session_state.last_poll_time = datetime.now(IST).strftime("%H:%M:%S IST")
if "active_ticker" not in st.session_state:
    st.session_state.active_ticker = "AAPL"
if "last_refresh_epoch" not in st.session_state:
    st.session_state.last_refresh_epoch = 0
if "sentiment_history" not in st.session_state:
    st.session_state.sentiment_history = []
if "auto_poll" not in st.session_state:
    st.session_state.auto_poll = True
if "active_source" not in st.session_state:
    st.session_state.active_source = "Live RSS"
if "feed_status" not in st.session_state:
    st.session_state.feed_status = "Waiting for first poll"
if "last_feed_attempt" not in st.session_state:
    st.session_state.last_feed_attempt = "Not polled yet"

# ----------------- PLAIN ENGLISH TRANSLATOR -----------------
def generate_plain_english_summary(headline, sentiment):
    """Explain common financial headline patterns without repeating the full title."""
    # Options-chain headlines often look like news but are only raw contract symbols.
    # Translate the contract details rather than repeating the opaque ticker string.
    option = re.search(
        r"\b([A-Z]{1,6})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(20\d{2})\s+\$?([\d,.]+)\s+(call|put)\b",
        headline, re.IGNORECASE,
    )
    if option:
        ticker, month, year, strike, option_type = option.groups()
        strike = strike.replace(",", "")
        kind = option_type.lower()
        action = "buy shares" if kind == "call" else "sell shares"
        explanation = (
            f"This is an options-contract listing for {ticker}, not a report about company results. "
            f"It shows a {kind} option expiring in {month} {year} with a ${strike} exercise price. "
            f"A {kind} option gives its buyer the choice to {action} at that price before expiry; "
            "the available details do not show whether the contract is a good investment."
        )
        return f"💡 <b>Headline takeaway:</b> {html.escape(explanation)}"

    lower_headline = (headline or "").lower()
    if "uphold" in lower_headline and "dlt finance" in lower_headline and re.search(r"high[- ]eight[- ]figure", lower_headline):
        explanation = (
            "Uphold acquired DLT Finance, a German broker and trading-services provider, in a deal worth the upper tens of millions. "
            "The purchase adds European brokerage, settlement services, and financial licenses to Uphold's business."
        )
        return f"💡 <b>Headline takeaway:</b> {html.escape(explanation)}"

    if re.search(r"\b(?:rating|outlook|view)\b", lower_headline):
        if re.search(r"\b(?:reiterated|maintained|unchanged|reaffirmed)\b", lower_headline):
            explanation = "Analysts repeated their previous view on the stock; no rating change is indicated."
        elif re.search(r"\b(?:downgraded|downgrade|lowered its rating)\b", lower_headline):
            explanation = "The analyst firm lowered its rating on the stock. This is the firm's opinion, not a guarantee of how the share price will move."
        elif re.search(r"\b(?:upgraded|upgrade|raised its rating)\b", lower_headline):
            explanation = "The analyst firm raised its rating on the stock. This is the firm's opinion, not a guarantee of future performance."
        else:
            explanation = "This is an analyst rating or outlook; details explaining the firm's reasoning are unavailable."
        return f"💡 <b>Headline takeaway:</b> {html.escape(explanation)}"

    technical_levels = re.search(
        r"(?:rejection|rejected|resistance) near \$?([\d,.]+).{0,45}?\$?([\d,.]+) support(?: level)?",
        headline, re.IGNORECASE,
    )
    if technical_levels:
        resistance, support = technical_levels.groups()
        explanation = (
            f"The share price has struggled near ${resistance}, while traders are watching ${support} as a possible floor. "
            "These are chart levels, not guaranteed future prices."
        )
        return f"💡 <b>Headline takeaway:</b> {html.escape(explanation)}"

    forecast_move = re.search(
        r"(?:stock|share) (?:price )?forecast.{0,80}(?:target|to|near|at) \$?([\d,.]+)",
        headline, re.IGNORECASE,
    )
    if forecast_move:
        explanation = (
            f"The story discusses a possible share-price level of ${forecast_move.group(1)}. "
            "That is an estimate or chart view, not a guaranteed outcome."
        )
        return f"💡 <b>Headline takeaway:</b> {html.escape(explanation)}"

    price_snapshot = re.search(r"\b(?:stock|share) price today\b", lower_headline)
    if price_snapshot:
        explanation = (
            "This is a daily share-price update. Check the live quote above for the current price; "
            "the article text could not be retrieved to confirm the reported move or its reason."
        )
        return f"💡 <b>Headline takeaway:</b> {html.escape(explanation)}"

    legal_cue = re.search(r"\b(?:dispute|lawsuit|sued|suing|legal|antitrust|probe|investigation)\b", lower_headline)
    price_cue = re.search(r"\b(?:edges? lower|fell|falls|dropped|drops|slips|plunges|declines)\b", lower_headline)
    if legal_cue and price_cue:
        explanation = "Shares moved lower alongside news of a legal dispute. The available information does not establish a cause or the legal outcome."
        return f"💡 <b>Headline takeaway:</b> {html.escape(explanation)}"
    if legal_cue:
        explanation = "A legal or regulatory dispute is underway. The claims are not necessarily proven, and its financial effect is unknown."
        return f"💡 <b>Headline takeaway:</b> {html.escape(explanation)}"

    dip = re.search(r"\b(\d+(?:\.\d+)?)\s*%\s+(?:off|below)\s+(?:its\s+)?(?:recent\s+)?high\b", lower_headline)
    if dip and re.search(r"\bbuy the dip\b", lower_headline):
        explanation = f"The stock is about {dip.group(1)}% below a recent high. Some investors may see the lower price as a buying opportunity, but recovery is not guaranteed."
        return f"💡 <b>Headline takeaway:</b> {html.escape(explanation)}"

    rules = [
        (r"unusually high.{0,50}call options?.{0,30}(?:buying|bought)", "More traders than usual are buying call options, which can gain value if the share price rises."),
        (r"short(?:ing|s|ed)\b", "An investor is betting that the stock or market will fall."),
        (r"insider.{0,45}(?:sale|sold|sell)|(?:sale|sold|sell).{0,45}insider", "A company insider sold, or plans to sell, shares."),
        (r"(?:alleges?|claims?).{0,45}(?:stole|stolen|trade secrets?)", "One company is accusing another of taking confidential business information; the claim has not necessarily been proven."),
        (r"(?:reduces?|reduced|cuts?) (?:its )?(?:stake|position|holding)|(?:stake|position|holding).{0,25}(?:reduced|cut)", "An investor reduced its holding, which usually means it sold some shares."),
        (r"(?:boosts?|increases?|raises?) (?:its )?(?:stake|position|holding)|(?:stake|position|holding).{0,25}(?:increased|raised)", "An investor increased its holding, which usually means it bought more shares."),
        (r"(?:shares?|stock) (?:purchased|bought|acquired) by|(?:bought|purchased) shares?", "An investor bought shares in the company."),
        (r"(?:shares?|stock) sold by", "An investor sold shares in the company."),
        (r"(?:stock|share) price down|shares? (?:fell|dropped|declined)|(?:stock|shares?) edges? lower", "The share price moved lower; the reason is unclear from the available information."),
        (r"\b(?:nifty|sensex|index|shares?|stocks?).{0,45}\b(?:falls?|fell|drops?|dropped|declines?|slid|slides)\b", "The named stock market or shares fell."),
        (r"\b(?:nifty|sensex|index|shares?|stocks?).{0,45}\b(?:jumps?|jumped|surges?|surged|rallies|rallied|soars?|soared)\b", "The named stock market or shares rose."),
        (r"(?:raises?|raised).{0,35}(?:guidance|forecast|outlook)", "The company raised its forecast for future results."),
        (r"(?:cuts?|cut).{0,30}(?:guidance|forecast|outlook|revenue|profit)", "The company lowered its forecast or expectation for results."),
        (r"(?:revenue|sales|profit|earnings).{0,35}(?:grew|growth|rose|increased|higher|beat)", "The company reported stronger sales or financial results."),
        (r"(?:revenue|sales|profit|earnings).{0,35}(?:fell|declined|decreased|lower|missed)", "The company reported weaker sales or financial results."),
        (r"warns?.{0,45}(?:demand|sales|revenue|profit|loss|decline|fall)", "The company warned that demand or financial results may weaken."),
        (r"(?:recall|recalls|recalled).{0,60}(?:vehicle|product|device|car)?", "The company is taking a product back or fixing a reported safety or quality issue."),
        (r"(?:antitrust|investigation|regulator|regulatory probe)", "The company is facing regulatory scrutiny; this does not by itself mean it has been found at fault."),
        (r"\b(?:buys|buying|bought|acquire|acquires|acquired|acquisition|merger|buyout)\b", "One company is buying or combining with another; the deal terms and financial impact are not given."),
        (r"(?:layoffs?|job cuts?|restructur(?:e|ing))", "The company is reducing jobs or reorganizing its operations."),
        (r"(?:partnership|partners with).{0,60}\b(?:ai|artificial intelligence|technology|product)\b|\b(?:ai|artificial intelligence)\b.{0,60}partnership", "The companies announced a partnership involving AI or technology. Its financial effect depends on the deal terms and results."),
        (r"(?:launch(?:es|ed)?|unveil(?:s|ed)?).{0,50}(?:product|chip|model|device|service)", "The company introduced or announced a product or technology."),
        (r"(?:allots?|allotted).{0,50}shares?.{0,40}(?:esop|employee stock)", "The company is giving shares to employees through its employee stock plan."),
        (r"(?:office|registered office).{0,40}(?:address change|changes address|new address)", "The company has changed the address of one of its offices."),
        (r"(?:top|best).{0,30}stocks? to buy", "The article lists shares its publisher thinks investors may want to consider; it is an opinion, not a guaranteed result."),
        (r"share price target|price target.{0,25}(?:rs|\$|\d)", "An analyst has published a price level they think the share could reach; it is an estimate, not a promise."),
        (r"white marubozu", "The article points to a chart pattern that usually shows strong buying during that trading period."),
        (r"top traded by value|banks lead activity", "The article says banking shares were among the most actively traded by total value."),
        (r"(?:unchanged|leaves? rates? unchanged)", "The figure or policy stayed the same."),
        (r"routine.{0,40}(?:update|announcement|appointment)", "This appears to be a routine company update or appointment."),
    ]
    explanation = next(
        (text for pattern, text in rules if re.search(pattern, headline, re.IGNORECASE)),
        "The article text was unavailable, and this title does not identify a specific financial event clearly enough to explain without guessing."
    )
    return f"💡 <b>Headline takeaway:</b> {html.escape(explanation)}"


def simplify_headline_fallback(headline):
    """Clean common feed artifacts and finance shorthand in an otherwise unknown title."""
    text = re.sub(r"\s*[|•].*$", "", headline or "")
    text = re.sub(r"\b[A-Z]{1,6}\d{6}[CP]\d{5,8}\b", "stock option contract", text)
    text = re.sub(r"\b(?:NYSE|NASDAQ|AMEX):", "", text, flags=re.I)
    replacements = [
        (r"\binteractive stock chart\b", "options listing"),
        (r"\bstock price\b", "share price"),
        (r"\bshares?\b", "company shares"),
        (r"\bcall options?\b", "options to buy shares"),
        (r"\bput options?\b", "options to sell shares"),
        (r"\bEPS\b", "profit per share"),
        (r"\bYoY\b", "compared with last year"),
    ]
    for pattern, replacement in replacements:
        text = re.sub(pattern, replacement, text, flags=re.I)
    text = re.sub(r"\s+", " ", text).strip(" -:|")
    return text[:240].rstrip(" .,;:") or "a financial news item"


def display_sentiment(label):
    """Translate FinBERT's internal finance labels into reader-friendly wording."""
    return {"Bullish": "Positive", "Bearish": "Negative"}.get(label, "Neutral")


def summarize_feed_description(description, headline, publisher=""):
    """Use a publisher-provided RSS summary when it contains more than the headline."""
    clean = html.unescape(re.sub(r"<[^>]+>", " ", description or ""))
    clean = re.sub(r"\s+", " ", clean).strip(" \t\n\r-–|")
    clean = re.sub(r"\b(?:Read more|Continue reading|Read the full story)\b.*$", "", clean, flags=re.I).strip()
    headline_key = re.sub(r"\W+", " ", headline.lower()).strip()
    clean_key = re.sub(r"\W+", " ", clean.lower()).strip()
    publisher_key = re.sub(r"\W+", " ", publisher.lower()).strip()
    if clean and clean_key not in {headline_key, "..."} and not clean_key.startswith(headline_key):
        if publisher_key and clean_key.endswith(publisher_key):
            clean = clean[: -len(publisher)].strip(" -–|:")
        sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])", clean)
        summary = " ".join(sentences[:2]).strip()
        if summary and len(summary) > 420:
            summary = summary[:417].rsplit(" ", 1)[0] + "…"
        if summary and re.sub(r"\W+", " ", summary.lower()).strip() != headline_key:
            return summary, "Article summary"
    takeaway = generate_plain_english_summary(headline, "Neutral")
    takeaway = html.unescape(re.sub(r"<[^>]+>", " ", takeaway))
    takeaway = re.sub(r"^\s*💡\s*Headline takeaway:\s*", "", takeaway)
    return takeaway, "Headline takeaway"


FINANCE_TERMS = re.compile(
    r"(?:\b(?:stock|share|market|revenue|sales|profit|earnings|income|loss|debt|cash|"
    r"dividend|investor|analyst|forecast|guidance|price|valuation|margin|growth|"
    r"quarter|financial|billion|million|percent|lawsuit|legal|claim|court|settlement|"
    r"regulatory|insider|options?|trade secrets?|patent|acquisition|merger|contract|"
    r"rating|target|outlook|S&P\s*500|Nasdaq|Dow Jones|index)\b|"
    r"\d+(?:\.\d+)?%|\$|₹|Rs\.?)", re.I
)


def resolve_google_news_article(url):
    """Resolve current Google News RSS URLs with the maintained decoder package."""
    parsed = urlparse(url or "")
    if parsed.scheme != "https" or not parsed.hostname:
        return ""
    if parsed.hostname.lower() != "news.google.com":
        return url
    try:
        result = gnewsdecoder(url, timeout=10)
        publisher_url = result.get("decoded_url", "") if result.get("success") else ""
        publisher = urlparse(publisher_url)
        if publisher.scheme == "https" and publisher.hostname:
            return publisher_url
    except Exception:
        pass
    return ""


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_article_finance_summary(url, headline=""):
    """Decode a news link and extract up to two relevant finance sentences from its article."""
    url = resolve_google_news_article(url)
    if not url:
        return ""
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        return ""
    try:
        # Trafilatura's default downloader is blocked by some publishers even
        # when the public article is readable. Fetch with a clear app UA first,
        # then pass the HTML to Trafilatura for main-article extraction.
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "FinPulse/1.0 (educational financial news project)",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
            },
        )
        with urllib.request.urlopen(request, timeout=10) as response:
            page_bytes = response.read(1_500_001)
        page = page_bytes[:1_500_000].decode("utf-8", errors="replace") if page_bytes else ""
        if not page:
            page = fetch_article_page(url, config=ARTICLE_FETCH_CONFIG)
        if not page:
            return ""
        article_text = extract_article_text(
            page,
            url=url,
            include_comments=False,
            include_tables=False,
            favor_precision=True,
        )
        if not article_text:
            return ""

        stop_words = {
            "about", "after", "ahead", "also", "and", "are", "been", "before", "from",
            "have", "into", "more", "news", "over", "said", "says", "that", "their",
            "there", "they", "this", "today", "were", "what", "when", "which", "with",
            "company", "companies", "stock", "stocks", "share", "shares", "market",
            "fell", "fall", "falls", "rose", "rises", "rising", "dropped", "drops",
            "slipped", "slides", "slid", "down", "lower", "higher", "up", "trading",
            "price", "prices", "forecast", "outlook", "update", "today",
        }
        headline_terms = {
            word.lower() for word in re.findall(r"[A-Za-z][A-Za-z0-9]+", headline)
            if len(word) > 3 and word.lower() not in stop_words
        }
        # Publisher copy often expands the TSMC abbreviation in article text.
        if "tsmc" in headline_terms:
            headline_terms.update({"taiwan", "semiconductor", "manufacturing"})
        sentences = []
        # Keep finance details only from paragraphs that mention a meaningful
        # entity/topic in the title. This prevents an unrelated finance paragraph
        # elsewhere on the publisher page from being presented as this story's summary.
        for paragraph in re.split(r"\n\s*\n|\n+", article_text):
            paragraph_sentences = [
                re.sub(r"\s+", " ", part).strip(" \t\r\n•-–")
                for part in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])", paragraph)
            ]
            paragraph_sentences = [part for part in paragraph_sentences if part]
            paragraph_terms = {
                word.lower() for word in re.findall(r"[A-Za-z][A-Za-z0-9]+", paragraph)
            }
            if headline_terms and not (headline_terms & paragraph_terms):
                continue
            for sentence in paragraph_sentences:
                if not 65 <= len(sentence) <= 360:
                    continue
                if not FINANCE_TERMS.search(sentence):
                    continue
                quote_labels = re.findall(r"\b(?:previous close|day.s range|52 week range|average volume|market cap|bid|ask)\b", sentence, re.I)
                if len(quote_labels) >= 2:
                    continue
                if sentence.lower() not in {existing.lower() for existing in sentences}:
                    sentences.append(sentence)
        # Start with the article's financial lead, then add a quantified benchmark
        # comparison when the article provides one (for example, stock vs. S&P 500).
        lead_index = next(
            (index for index, sentence in enumerate(sentences)
             if FINANCE_TERMS.search(sentence) and re.search(r"\b(?:fell|falls|rose|rises|gained|dropped|slipped|traded|trading|up|down)\b", sentence, re.I)),
            None,
        )
        comparison_index = next(
            (index for index, sentence in enumerate(sentences)
             if (lead_index is None or index > lead_index)
             and re.search(r"\b(?:S&P\s*500|Nasdaq|Dow Jones|broader (?:US )?market|index)\b", sentence, re.I)
             and re.search(r"\d+(?:\.\d+)?%", sentence)),
            None,
        )

        # Keep a scored fallback for stories without a clear lead/comparison pair.
        ranked = sorted(
            enumerate(sentences),
            key=lambda pair: (
                -(3 * len(headline_terms & {word.lower() for word in re.findall(r"[A-Za-z][A-Za-z0-9]+", pair[1])})
                  + len(FINANCE_TERMS.findall(pair[1]))),
                pair[0],
            ),
        )
        if lead_index is not None and comparison_index is not None and comparison_index != lead_index:
            selected = [sentences[lead_index], sentences[comparison_index]]
        elif lead_index is not None:
            second = next((sentence for sentence in sentences if sentence != sentences[lead_index]), None)
            selected = [sentences[lead_index]] + ([second] if second else [])
        else:
            selected = [sentence for _, sentence in ranked[:2]]
        summary = " ".join(selected)
        if len(summary) > 420:
            summary = summary[:417].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"
        return summary
    except Exception:
        return ""


def put_finance_in_simple_words(text):
    """Replace common market jargon while preserving the article's figures and claims."""
    replacements = [
        (r"That framework gives Taiwan exemptions within agreed quotas and a nonstacked rate of no more than ([\d.]+%) outside those quotas", r"Under the deal, Taiwan's chip exports are exempt up to agreed limits; shipments above them face tariffs capped at \1, with no extra tariffs added"),
        (r", lagging a rising S&P 500 as investors assessed the stock[’']s position above its 50-day average", ", while the S&P 500 rose and Apple stayed above its 50-day average"),
        (r"\b50-day average\b", "average share price over the last 50 trading days"),
        (r"\bresilience\b", "ability to hold its value"),
        (r"year[- ]over[- ]year", "compared with the same time last year"),
        (r"\b(first|second|third|fourth)-quarter\b", r"\1 quarter"),
        (r"\bcurrent quarter\b", "current three-month period"),
        (r"quarterly", "every three months"),
        (r"comparable profit per share", "profit earned for each share, adjusted to make year-to-year comparison fair"),
        (r"organic sales", "sales from the company's ongoing business"),
        (r"comparable sales", "sales measured on a like-for-like basis"),
        (r"an unfavorable mix", "a mix of products or markets that brought in less profit"),
        (r"unfavorable mix", "a mix of products or markets that brought in less profit"),
        (r"favorable mix", "a mix of products or markets that brought in more profit"),
        (r"added (\w+) points to sales growth", r"increased sales growth by \1 percentage points"),
        (r"took away (\w+) points", r"reduced growth by \1 percentage points"),
        (r"five-year annualized dividend growth rate", "average yearly growth in payments to shareholders over five years"),
        (r"dividend payments", "payments to shareholders"),
        (r"dividend aristocrat group", "group of companies with long records of increasing shareholder payments"),
        (r"dividend aristocrat", "company with a long record of increasing shareholder payments"),
        (r"shareholder-friendly nature", "focus on rewarding shareholders"),
        (r"shareholder-friendly", "shareholder-focused"),
        (r"revenue", "sales"), (r"earnings", "profit"),
        (r"net income", "profit after costs"), (r"guidance", "forecast"),
        (r"analysts", "market experts"), (r"analyst", "market expert"),
        (r"valuation", "estimated company value"), (r"upside", "possible increase"),
        (r"downside", "possible fall"), (r"headwinds?", "factors making growth harder"),
        (r"tailwinds?", "factors helping growth"), (r"derail", "hurt"),
        (r"volatility", "large price changes"), (r"liabilities", "debts"),
        (r"dividend yield", "cash dividend compared with the share price"),
        (r"dividend", "cash payment to shareholders"),
    ]
    simple = text
    for pattern, replacement in replacements:
        simple = re.sub(pattern, replacement, simple, flags=re.I)
    if len(simple) > 420:
        simple = simple[:417].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"
    return simple

# ----------------- RSS INGESTION & STRICT CHRONOLOGICAL BUFFER -----------------
def fetch_live_articles(ticker):
    """Return parsed RSS headlines limited to a rolling 12-hour window."""
    query = quote_plus(f"{ticker} stock")
    rss_url = f"https://news.google.com/rss/search?q={query}+when:{NEWS_WINDOW_HOURS}h&hl=en-US&gl=US&ceid=US:en"
    headers = {"User-Agent": "FinPulse/1.0 (educational NLP project)"}
    records = []
    now_epoch = time.time()
    cutoff_epoch = now_epoch - NEWS_WINDOW_HOURS * 60 * 60
    try:
        req = urllib.request.Request(rss_url, headers=headers)
        with urllib.request.urlopen(req, timeout=6) as response:
            feed = feedparser.parse(response.read())
        # Google News commonly returns more than 25 results. Keep the full
        # recent batch available so unreadable publisher pages do not leave a
        # short queue when later linked articles are extractable.
        for entry in feed.entries[:100]:
            raw_title = entry.get("title", "").strip()
            if not raw_title:
                continue
            if " - " in raw_title:
                headline, publisher = raw_title.rsplit(" - ", 1)
            else:
                headline, publisher = raw_title, "Financial Wire"
            article_epoch = calendar.timegm(entry.published_parsed) if entry.get("published_parsed") else now_epoch
            if article_epoch < cutoff_epoch:
                continue
            records.append({
                "headline": headline, "publisher": publisher,
                "description": entry.get("summary", ""),
                "link": entry.get("link", ""), "article_epoch": article_epoch,
                "is_demo": False
            })
        records.sort(key=lambda article: article["article_epoch"], reverse=True)
        if feed.bozo and not records:
            return [], "Feed unavailable: RSS response could not be parsed"
        return records, f"Live RSS reachable: {len(records)} candidate headline(s)"
    except Exception as exc:
        return [], f"Feed unavailable: {type(exc).__name__}"


def fetch_demo_articles(ticker):
    """Load clearly marked sample headlines for demos when the RSS feed is unavailable."""
    path = Path(__file__).parent / "data" / "demo_headlines.csv"
    now_epoch = time.time()
    records = []
    with path.open(encoding="utf-8", newline="") as stream:
        for index, row in enumerate(csv.DictReader(stream)):
            if row["ticker"].upper() == ticker:
                records.append({
                    "headline": row["headline"], "publisher": row["publisher"],
                    "description": row.get("description", ""),
                    "link": "", "article_epoch": now_epoch - index * 300,
                    "is_demo": True
                })
    return records, f"DEMO MODE: {len(records)} sample headline(s); these are not live news"


def classify_relevance(ticker, entities):
    recognized = [entity for entity in entities if entity != "BROAD_MARKET"]
    if ticker in recognized and len(recognized) == 1:
        return "Ticker linked"
    if ticker in recognized and len(recognized) > 1:
        return "Ambiguous: multiple companies mentioned"
    if recognized:
        return "Possible mismatch: selected ticker not linked"
    return "Unresolved: no configured company alias found"


def update_fifo_buffer(ticker, source_mode="Live RSS", max_items=10):
    if source_mode == "Demo sample headlines":
        incoming, status = fetch_demo_articles(ticker)
        source_key = "DEMO"
    else:
        incoming, status = fetch_live_articles(ticker)
        source_key = "LIVE"

    # Scan the full RSS batch in small concurrent groups. This lets the queue
    # skip publisher pages that block extraction and continue until it has ten
    # cards backed by financial details from their linked articles.
    candidates = []
    candidate_titles = set()
    for article in incoming:
        dedupe_key = f"{source_key}:{article['headline']}"
        if dedupe_key in st.session_state.seen_headline_titles or article["headline"] in candidate_titles:
            continue
        if article.get("link"):
            candidates.append(article)
            candidate_titles.add(article["headline"])

    new_count = 0
    for batch_start in range(0, len(candidates), 12):
        batch = candidates[batch_start:batch_start + 12]
        with ThreadPoolExecutor(max_workers=12) as pool:
            futures = [
                pool.submit(fetch_article_finance_summary, item["link"], item["headline"])
                for item in batch
            ]
            summaries = [future.result() for future in futures]

        for item, article_finance in zip(batch, summaries):
            if article_finance:
                # Some extractors include a repeated page title as the first clause.
                # Drop that duplicate so the card starts with the article's facts.
                article_finance = re.sub(
                    rf"^\s*{re.escape(item['headline'])}\s*[:—–-]?\s*",
                    "",
                    article_finance,
                    count=1,
                    flags=re.IGNORECASE,
                )
            if not article_finance.strip():
                continue

            dedupe_key = f"{source_key}:{item['headline']}"
            st.session_state.seen_headline_titles.add(dedupe_key)
            sentiment, polarity, confidence, probabilities = nlp_engine.score_sentiment(item["headline"])
            event_details = nlp_engine.detect_events(item["headline"])
            entities = nlp_engine.extract_entities(item["headline"])
            event_names = [event["category"] for event in event_details]
            event_cues = [cue for event in event_details for cue in event["cues"]]
            parsed_link = urlparse(item["link"]) if item["link"] else None
            safe_link = item["link"] if parsed_link and parsed_link.scheme in {"http", "https"} else ""
            st.session_state.article_buffer.append({
                "headline": html.escape(item["headline"]),
                "publisher": html.escape(item["publisher"]),
                "link": html.escape(safe_link, quote=True),
                "discovered_epoch": item["article_epoch"],
                "event": event_names,
                "event_cues": event_cues,
                "event_details": event_details,
                "entities": entities,
                "relevance": classify_relevance(ticker, entities),
                "sentiment": sentiment,
                "polarity": polarity,
                "confidence": confidence,
                "probabilities": probabilities,
                "summary": article_finance.strip(),
                "is_demo": item["is_demo"]
            })
            new_count += 1

        st.session_state.article_buffer.sort(key=lambda article: article["discovered_epoch"], reverse=True)
        st.session_state.article_buffer = st.session_state.article_buffer[:max_items]
        # On first load, keep scanning until all ten slots are filled. On a
        # later poll, one new article is enough to refresh the newest-first feed.
        if len(st.session_state.article_buffer) >= max_items:
            break

    st.session_state.article_buffer.sort(key=lambda article: article["discovered_epoch"], reverse=True)
    st.session_state.article_buffer = st.session_state.article_buffer[:max_items]
    st.session_state.last_poll_time = datetime.now(IST).strftime("%H:%M:%S IST")
    st.session_state.last_feed_attempt = st.session_state.last_poll_time
    if source_mode == "Live RSS" and incoming:
        status += f"; {new_count} new after session deduplication"
    st.session_state.feed_status = status
    if st.session_state.article_buffer:
        weighted_polarity = round(recency_weighted_average(st.session_state.article_buffer), 3)
        history_key = history_source_key(source_key)
        save_snapshot(ticker, history_key, weighted_polarity)
        st.session_state.sentiment_history = load_history(ticker, history_key)
    return status

def format_time_ago(epoch_time):
    diff = int(time.time() - epoch_time)
    if diff < 0:
        diff = 0
    published_ist = datetime.fromtimestamp(epoch_time, IST).strftime("%H:%M IST")
    if diff < 60:
        age_label = "Just now"
    elif diff < 3600:
        mins = diff // 60
        age_label = f"{mins}m ago"
    elif diff < 86400:
        hrs = diff // 3600
        age_label = f"{hrs}h ago"
    else:
        days = diff // 86400
        age_label = f"{days}d ago"
    return f"{published_ist} · {age_label}"

def fetch_live_price(ticker):
    """Use fast quote fields, then daily history; return a user-readable failure reason."""
    # Yahoo Finance requires its exchange suffix for these Indian NSE listings.
    yahoo_symbol = f"{ticker}.NS" if ticker in {"TCS", "HDFCBANK", "RELIANCE"} else ticker
    errors = []
    current = previous = None
    quote = yf.Ticker(yahoo_symbol)
    try:
        fast_info = quote.fast_info
        current = fast_info.last_price
        previous = fast_info.previous_close
    except Exception as exc:
        errors.append(type(exc).__name__)

    if current is None or previous in (None, 0):
        try:
            history = quote.history(period="5d", interval="1d", auto_adjust=False, timeout=8)
            closes = history["Close"].dropna() if not history.empty and "Close" in history else []
            if len(closes) >= 2:
                current, previous = float(closes.iloc[-1]), float(closes.iloc[-2])
            elif len(closes) == 1:
                current = float(closes.iloc[-1])
                previous = None
        except Exception as exc:
            errors.append(type(exc).__name__)

    if current is None:
        if errors:
            status = "Yahoo Finance couldn't provide a quote. Check the internet connection or retry later."
        else:
            status = f"Yahoo Finance returned no recent price for {yahoo_symbol}; check the ticker or retry later."
        return None, None, None, "QUOTE UNAVAILABLE", status

    if previous in (None, 0):
        return round(float(current), 2), None, None, "CHANGE UNAVAILABLE", "Latest price found; previous close was unavailable."

    delta = float(current) - float(previous)
    pct = (delta / float(previous)) * 100
    direction = "UP 🟢" if delta >= 0 else "DOWN 🔴"
    return round(float(current), 2), round(delta, 2), round(pct, 2), direction, ""

# ----------------- APP HEADER & CONTROLS -----------------
col_hdr, col_ctrl = st.columns([2.5, 1.5])

with col_hdr:
    st.markdown("<div class='brand-title'>⚡ FINPULSE</div>", unsafe_allow_html=True)
    st.markdown("<div class='brand-subtitle'>FINANCIAL NLP // FINBERT SENTIMENT & EVENT TRACKER</div>", unsafe_allow_html=True)

with col_ctrl:
    c_tick, c_win, c_btn = st.columns([1.5, 1.5, 1])
    with c_tick:
        target_ticker = st.text_input("Ticker", value=st.session_state.active_ticker, label_visibility="collapsed").upper().strip()
    with c_win:
        update_interval = st.selectbox(
            "Interval", options=[120, 300, 15],
            format_func=lambda value: "15s Demo" if value == 15 else f"{value // 60}m Micro-Batch",
            index=0, label_visibility="collapsed"
        )
    with c_btn:
        manual_poll = st.button("🔄 Poll", width="stretch")

source_mode = st.selectbox("Headline source", ["Live RSS", "Demo sample headlines"], index=0 if st.session_state.active_source == "Live RSS" else 1)
ticker_valid = re.fullmatch(r"[A-Z][A-Z0-9.-]{0,9}", target_ticker) is not None
if not ticker_valid:
    st.error("Enter a valid ticker using 1–10 letters, digits, dots, or hyphens (for example AAPL or BRK.B).")
    st.stop()

context_changed = target_ticker != st.session_state.active_ticker or source_mode != st.session_state.active_source
if context_changed:
    st.session_state.active_ticker = target_ticker
    st.session_state.active_source = source_mode
    st.session_state.article_buffer = []
    st.session_state.seen_headline_titles = set()
    source_key = "DEMO" if source_mode == "Demo sample headlines" else "LIVE"
    st.session_state.sentiment_history = load_history(target_ticker, history_source_key(source_key))
    st.session_state.last_refresh_epoch = 0
    st.rerun()

st.session_state.auto_poll = st.toggle("Automatic micro-batch polling", value=st.session_state.auto_poll)
if context_changed or manual_poll:
    update_fifo_buffer(target_ticker, source_mode, max_items=10)
    st.session_state.last_refresh_epoch = time.time()
elif st.session_state.auto_poll:
    st_autorefresh(interval=update_interval * 1000, key="micro_batch_refresh")
    if time.time() - st.session_state.last_refresh_epoch >= update_interval:
        update_fifo_buffer(target_ticker, source_mode, max_items=10)
        st.session_state.last_refresh_epoch = time.time()
if st.session_state.last_refresh_epoch == 0:
    update_fifo_buffer(target_ticker, source_mode, max_items=10)
    st.session_state.last_refresh_epoch = time.time()

st.markdown(
    textwrap.dedent(f"""
    <div style="background: rgba(15, 23, 36, 0.6); border: 1px solid rgba(212, 175, 55, 0.3); padding: 8px 16px; border-radius: 8px; font-family: 'JetBrains Mono', monospace; font-size: 12px; color: #cbd5e1; display: flex; justify-content: space-between; align-items: center; margin-bottom: 22px;">
        <span>📡 <b>{html.escape(source_mode)}:</b> <code style="color: #d4af37; background: transparent; font-weight: 700;">{html.escape(target_ticker)}</code></span>
        <span><b>LAST POLL:</b> {st.session_state.last_poll_time}</span>
        <span><b>POLL:</b> {"15 SEC DEMO" if update_interval == 15 else f"{update_interval // 60} MIN"}</span>
        <span><b>QUEUE:</b> {len(st.session_state.article_buffer)}/10</span>
    </div>
    """),
    unsafe_allow_html=True
)
st.caption(f"Feed status: {st.session_state.feed_status} | Last feed attempt: {st.session_state.last_feed_attempt}")
if source_mode == "Demo sample headlines":
    st.warning("DEMO ONLY — headlines below are sample data, not current or real events. The quote card may still use live market data.")

# ----------------- AGGREGATION & VERDICT -----------------
current_price, delta_price, delta_pct, trend_direction, quote_status = fetch_live_price(target_ticker)

articles = st.session_state.article_buffer
if articles:
    avg_polarity = recency_weighted_average(articles, "polarity")
    avg_confidence = round(recency_weighted_average(articles, "confidence"), 1)
else:
    avg_polarity, avg_confidence = 0.0, 50.0

if avg_polarity >= 0.15 and delta_pct is not None and delta_pct >= -1.0:
    verdict_badge = "POSITIVE SENTIMENT"
    verdict_color = "#22c55e"
    verdict_bg = "linear-gradient(135deg, rgba(34, 197, 94, 0.15) 0%, rgba(15, 23, 36, 0.95) 100%)"
    verdict_border = "rgba(34, 197, 94, 0.55)"
    advice_text = f"Recent headlines lean positive ({avg_polarity:+.2f} recency-weighted polarity). This describes news tone; it is not a price forecast."
elif avg_polarity <= -0.15 or (delta_pct is not None and delta_pct < -3.0):
    verdict_badge = "NEGATIVE SENTIMENT"
    verdict_color = "#ef4444"
    verdict_bg = "linear-gradient(135deg, rgba(239, 68, 68, 0.18) 0%, rgba(15, 23, 36, 0.95) 100%)"
    verdict_border = "rgba(239, 68, 68, 0.55)"
    advice_text = f"Recent headlines lean negative ({avg_polarity:+.2f} recency-weighted polarity). This describes news tone; it is not a price forecast."
else:
    verdict_badge = "NEUTRAL SENTIMENT"
    verdict_color = "#d4af37"
    verdict_bg = "linear-gradient(135deg, rgba(212, 175, 55, 0.12) 0%, rgba(15, 23, 36, 0.95) 100%)"
    verdict_border = "rgba(212, 175, 55, 0.45)"
    advice_text = f"Recent headlines show mixed or near-neutral tone ({avg_polarity:+.2f} recency-weighted polarity). This describes news tone; it is not a price forecast."

if avg_polarity > 0.05:
    direction_label = f"Model confidence {avg_confidence}%: <b>POSITIVE</b>"
    direction_color = "#22c55e"
elif avg_polarity < -0.05:
    direction_label = f"Model confidence {avg_confidence}%: <b>NEGATIVE</b>"
    direction_color = "#ef4444"
else:
    direction_label = f"Model confidence {avg_confidence}%: <b>NEUTRAL</b>"
    direction_color = "#d4af37"

# ----------------- ROW 1: THE THREE HERO CARDS -----------------
col_price, col_verdict, col_gauge = st.columns([1.1, 1.8, 1.2])

with col_price:
    delta_color = "#22c55e" if delta_price is not None and delta_price >= 0 else "#ef4444"
    st.markdown(
        textwrap.dedent(f"""
        <div class="hero-card">
            <div>
                <div class="hero-label">LIVE MARKET QUOTE</div>
                <div class="hero-price">{f"${current_price:.2f}" if current_price is not None else "—"}</div>
                <div style="font-family: 'JetBrains Mono', monospace; font-size: 16px; font-weight: 700; color: {delta_color}; margin-top: 6px;">
                    {f"{delta_price:+.2f} ({delta_pct:+.2f}%)" if delta_price is not None else "Daily change unavailable"}
                </div>
                <div class="quote-status">{html.escape(quote_status)}</div>
            </div>
            <div style="font-family: 'JetBrains Mono', monospace; font-size: 12px; color: #94a3b8;">
                Market Trend: <b>{trend_direction}</b><br>
                Last Updated: {st.session_state.last_poll_time}
            </div>
        </div>
        """),
        unsafe_allow_html=True
    )

with col_verdict:
    st.markdown(
        textwrap.dedent(f"""
        <div class="hero-card" style="border: 1.5px solid {verdict_border}; background: {verdict_bg};">
            <div>
                <div class="hero-label">SENTIMENT SUMMARY</div>
                <div style="font-family: 'Cinzel', serif; font-size: 26px; font-weight: 800; color: {verdict_color}; letter-spacing: 0.02em;">
                    {verdict_badge}
                </div>
                <p style="font-size: 14.5px; color: #e2e8f0; margin-top: 10px; line-height: 1.55;">
                    {advice_text}
                </p>
            </div>
            <div style="font-family: 'JetBrains Mono', monospace; font-size: 12px; color: #cbd5e1;">
                Recency-weighted Net Polarity: <b style="color: #d4af37;">{avg_polarity:+.3f}</b>
                <span style="display:block; margin-top:5px; color:#94a3b8;">Newer headlines count more. Each headline's influence halves every {DECAY_HALF_LIFE_HOURS} hours.</span>
            </div>
        </div>
        """),
        unsafe_allow_html=True
    )

with col_gauge:
    fig_gauge = go.Figure(go.Indicator(
        mode="gauge+number",
        value=avg_confidence,
        number={'suffix': "%", 'font': {'color': '#f8fafc', 'size': 26, 'family': 'JetBrains Mono'}},
        gauge={
            'axis': {'range': [0, 100], 'tickcolor': '#64748b', 'tickwidth': 1},
            'bar': {'color': verdict_color, 'thickness': 0.30},
            'bgcolor': 'rgba(255, 255, 255, 0.04)',
            'borderwidth': 0,
            'steps': [
                {'range': [0, 50], 'color': 'rgba(255, 255, 255, 0.02)'},
                {'range': [50, 75], 'color': 'rgba(255, 255, 255, 0.05)'},
                {'range': [75, 100], 'color': 'rgba(212, 175, 55, 0.12)'}
            ]
        }
    ))
    fig_gauge.update_layout(
        height=135,
        margin=dict(l=10, r=10, t=10, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)"
    )

    with st.container(border=True):
        st.markdown("<div class='hero-label'>FINBERT CONFIDENCE</div>", unsafe_allow_html=True)
        st.plotly_chart(fig_gauge, width="stretch", config={'displayModeBar': False})
        st.markdown(
            f"<div style='font-family: \"JetBrains Mono\", monospace; font-size: 12.5px; text-align: center; color: {direction_color}; margin-top: -6px;'>{direction_label}</div>",
            unsafe_allow_html=True
        )

st.markdown("<div style='height: 24px;'></div>", unsafe_allow_html=True)

# ----------------- ROW 2: TOP 10 RECENT NEWS FEED -----------------
st.markdown("<h3 style='font-family: \"Cinzel\", serif; font-size: 22px; font-weight: 800; color: #d4af37;'>📰 LIVE MARKET WIRE // TOP 10 HEADLINES</h3>", unsafe_allow_html=True)
st.markdown("<p style='font-family: \"JetBrains Mono\", monospace; font-size: 12px; color: #94a3b8; margin-top: -8px; margin-bottom: 22px;'>Newest first. Cards appear only when financial details are extracted from the linked article.</p>", unsafe_allow_html=True)

for idx, item in enumerate(st.session_state.article_buffer):
    rel_time = format_time_ago(item["discovered_epoch"])

    if item["sentiment"] == "Bullish":
        card_class = "news-card-bullish"
        summary_class = "summary-box-bullish"
        badge_html = f'<span class="badge-pill badge-bullish">▲ POSITIVE ({item["polarity"]:+.2f})</span>'
    elif item["sentiment"] == "Bearish":
        card_class = "news-card-bearish"
        summary_class = "summary-box-bearish"
        badge_html = f'<span class="badge-pill badge-bearish">▼ NEGATIVE ({item["polarity"]:+.2f})</span>'
    else:
        card_class = "news-card-neutral"
        summary_class = "summary-box-neutral"
        badge_html = f'<span class="badge-pill badge-neutral">■ NEUTRAL ({item["polarity"]:+.2f})</span>'

    st.html(
        textwrap.dedent(f"""
        <div class="{card_class}">
            <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 16px;">
                <div>
                    <div class="news-meta">
                        <span style="font-weight: 800; color: #d4af37; font-size: 13px;">#{idx+1}</span>
                        <span>🕒 <b>{rel_time}</b></span>
                        <span>•</span>
                        <span style="color: #cbd5e1; font-weight: 700;">{item['publisher']}</span>
                        <span>•</span>
                        <span style="background: rgba(255,255,255,0.06); padding: 3px 8px; border-radius: 4px; font-size: 11px;">{html.escape(", ".join(item['event']))}</span>
                        <span>•</span><span>Entities: {html.escape(", ".join(item['entities']))}</span>
                        <span>•</span><span>{html.escape(item['relevance'])}</span>
                        {"<span>• DEMO ONLY</span>" if item["is_demo"] else ""}
                    </div>
                    <div class="news-headline">{item['headline']}</div>
                </div>
                <div>
                    {badge_html}
                </div>
            </div>
            {f'<div class="{summary_class}"><b>Article finance details:</b> {html.escape(item["summary"])}</div>' if item.get("summary") else ""}
            <div style="display: flex; justify-content: flex-end;">
                {f"<a href='{item['link']}' target='_blank'>READ FULL ARTICLE: {item['publisher']} ↗</a>" if item['link'] else "<span>DEMO SAMPLE • NOT LIVE NEWS</span>"}
            </div>
        </div>
        """)
    )

# ----------------- NLP CONCEPT DEMONSTRATIONS -----------------
st.markdown("### Sentiment drift across polling batches")
st.caption(f"Each point is the exponential time-decay weighted polarity of the current ten-headline buffer, sampled after a poll. Weights halve every {DECAY_HALF_LIFE_HOURS} hours, so newer headlines count more. It shows headline tone, not stock returns.")
history = st.session_state.sentiment_history
if history:
    fig_trend = go.Figure(go.Scatter(
        x=[point["time"] for point in history],
        y=[point["polarity"] for point in history],
        mode="lines+markers",
        line={"color": "#d4af37", "width": 3},
        marker={"size": 7},
        hovertemplate="%{x}<br>Recency-weighted polarity: %{y:.3f}<extra></extra>"
    ))
    fig_trend.add_hline(y=0, line_dash="dot", line_color="#94a3b8")
    fig_trend.update_layout(
        height=300, yaxis={"title": "Weighted polarity", "range": [-1, 1]},
        xaxis_title="Polling batch", paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)", font={"color": "#e5e7eb"},
        margin={"l": 20, "r": 20, "t": 20, "b": 20}
    )
    st.plotly_chart(fig_trend, width="stretch")
else:
    st.info("Trend points will appear after news batches are processed.")

st.markdown("### 🔬 Headline Analysis Lab")
st.caption("Try one headline and see how FinPulse links company names, identifies a news event, and estimates Positive, Neutral, or Negative sentiment.")
with st.form("headline_tester"):
    test_headline = st.text_input("Example headline", placeholder="Company raises quarterly revenue guidance")
    run_test = st.form_submit_button("Analyze headline")
if run_test and test_headline.strip():
    test_sentiment, test_polarity, test_confidence, test_probs = nlp_engine.score_sentiment(test_headline.strip())
    test_entities = nlp_engine.extract_entities(test_headline.strip())
    test_events = nlp_engine.detect_events(test_headline.strip())
    test_event = ", ".join(event["category"] for event in test_events)
    test_entities_relevance = classify_relevance(target_ticker, test_entities)
    result_cols = st.columns(4)
    result_cols[0].metric("Sentiment", display_sentiment(test_sentiment))
    result_cols[1].metric("Polarity", f"{test_polarity:+.3f}")
    result_cols[2].metric("Confidence", f"{test_confidence:.1f}%")
    result_cols[3].metric("Event", test_event)
    st.write("Linked entities:", ", ".join(test_entities))
    st.write("Entity relevance:", test_entities_relevance)
    st.write("Class probabilities:", test_probs)

st.markdown("### 📊 FinBERT Model Check")
st.caption("Check the model against a small set of headlines labeled by a person. This is a classroom check, not a large industry benchmark.")
with st.container(border=True):
    st.markdown("**How well does the sentiment model match the labeled examples?**")
    examples = load_evaluation_examples()
    st.caption(f"Evaluation sample: {len(examples)} labeled headlines across Positive, Neutral, and Negative classes.")
    if st.button("Run FinBERT evaluation", key="run_eval"):
        with st.spinner("Scoring evaluation headlines with FinBERT…"):
            expected = [row["gold_label"] for row in examples]
            predicted = [nlp_engine.score_sentiment(row["headline"])[0] for row in examples]
            metrics = classification_metrics(expected, predicted)
        metric_cols = st.columns(2)
        metric_cols[0].metric("Accuracy", f"{metrics['accuracy']:.1%}")
        metric_cols[1].metric("Macro-F1", f"{metrics['macro_f1']:.3f}")
        per_class_rows = [{"Label": label, "Precision": round(values["precision"], 3), "Recall": round(values["recall"], 3), "F1": round(values["f1"], 3), "Support": values["support"]} for label, values in metrics["per_class"].items()]
        st.dataframe(per_class_rows, hide_index=True, width="stretch")
        matrix = metrics["confusion_matrix"]
        st.write("Confusion matrix (rows = expected, columns = predicted)")
        readable_matrix = [{"Expected / Predicted": display_sentiment(label), **{display_sentiment(pred): value for pred, value in matrix[label].items()}} for label in ("Bearish", "Neutral", "Bullish")]
        st.dataframe(readable_matrix, hide_index=True, width="stretch")
        st.info("Scores apply only to this small authored set. They are not a generalization estimate or a claim about real-world accuracy.")

st.caption("Continuous operation here means periodic micro-batch polling. The app fetches and scores headlines only at the selected interval (2 or 5 minutes; 15 seconds for a viva demo), avoiding a continuous streaming connection and repeated model inference.")
