"""
Configuration file for the website pipeline project.
Contains sample websites and pipeline settings.
"""

# Sample websites to crawl (5-10 websites)
SAMPLE_WEBSITES = [
    "https://www.stripe.com",
    "https://www.airbnb.com",
    "https://www.shopify.com",
    "https://www.notion.so",
    "https://www.vercel.com",
    "https://www.digitalocean.com",
    "https://www.cloudflare.com",
    "https://www.github.com",
]

# Pipeline configuration
PIPELINE_CONFIG = {
    "max_pages_per_site": 10,  # Maximum pages to crawl per website
    "timeout": 30,  # Request timeout in seconds
    "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "retry_attempts": 3,
    "retry_delay": 5,  # seconds
}

# URL patterns for case studies
CASE_STUDY_PATTERNS = [
    "case-study",
    "case-studies",
    "success-stories",
    "success-story",
    "customers",
    "customer-stories",
    "portfolio",
    "work",
    "examples",
]

# HTML class/id keywords for section detection
SECTION_KEYWORDS = {
    "navbar": ["nav", "navbar", "navigation", "menu", "header"],
    "footer": ["footer", "foot"],
    "case_study": ["case-study", "case_study", "success-story", "portfolio-item"],
}

# Data storage paths
DATA_BASE_PATH = "data"
RAW_DATA_PATH = f"{DATA_BASE_PATH}/raw"
PROCESSED_DATA_PATH = f"{DATA_BASE_PATH}/processed"
AGGREGATED_DATA_PATH = f"{DATA_BASE_PATH}/aggregated"

