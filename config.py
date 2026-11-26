"""
config.py
Configuration file containing company entity registries and financial event taxonomy.
"""

# 1. Company Name & Alias Registry for NER / Entity Linking
COMPANY_REGISTRY = {
    "NVDA": ["Nvidia", "NVDA", "Jensen Huang"],
    "AAPL": ["Apple", "AAPL", "iPhone", "Tim Cook"],
    "TSLA": ["Tesla", "TSLA", "Elon Musk"],
    "MSFT": ["Microsoft", "MSFT", "Satya Nadella", "Azure"],
    "AMZN": ["Amazon", "AMZN", "AWS", "Jeff Bezos", "Andy Jassy"],
    "GOOGL": ["Google", "Alphabet", "GOOGL", "Sundar Pichai"],
    "INFY": ["Infosys", "INFY", "Salil Parekh"],
    "RELIANCE": ["Reliance", "Jio", "Mukesh Ambani", "RIL"],
    "TCS": ["TCS", "Tata Consultancy Services", "K Krithivasan"],
    "HDFCBANK": ["HDFC Bank", "HDFC", "Sashidhar Jagdishan"]
}

# 2. Financial Event Taxonomy (Regex Keyword Matchers)
EVENT_TAXONOMY = {
    "Earnings & Guidance": [
        r"\bearnings\b", r"\brevenue\b", r"\bprofit\b", r"\bguidance\b", 
        r"\bebitda\b", r"\bquarterly\b", r"\beps\b", r"\bsales\b", r"\bresults\b"
    ],
    "M&A & Regulatory": [
        r"\bacquisition\b", r"\bmerger\b", r"\bantitrust\b", r"\bsec\b", 
        r"\blawsuit\b", r"\bregulatory\b", r"\bfine\b", r"\binvestigation\b"
    ],
    "Product & AI Innovation": [
        r"\blaunch\b", r"\bunveil\b", r"\bchip\b", r"\bdatacenter\b", 
        r"\bai model\b", r"\bcloud\b", r"\bpatent\b", r"\bsoftware\b"
    ],
    "Macro & Policy": [
        r"\bfed\b", r"\brate cut\b", r"\brate hike\b", r"\binflation\b", 
        r"\btariff\b", r"\bgdp\b", r"\binterest rate\b", r"\brbi\b"
    ],
    "Leadership & Restructuring": [
        r"\bceo\b", r"\bcfo\b", r"\blayoffs\b", r"\bjob cuts\b", 
        r"\bappointed\b", r"\bresigns\b", r"\brestructure\b"
    ]
}

# Default RSS source (Yahoo Finance Global Business Top News)
RSS_FEED_URL = "https://finance.yahoo.com/news/rssindex"