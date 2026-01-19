"""
Website crawler module.
Fetches homepage and internal pages (navbar, footer, case studies) from websites.
"""

import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from typing import List, Dict, Optional
from datetime import datetime
import time
import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.config import PIPELINE_CONFIG, CASE_STUDY_PATTERNS
from src.utils.logger import setup_logger

logger = setup_logger("crawler")


class WebsiteCrawler:
    """Crawler for fetching website pages."""
    
    def __init__(self):
        self.config = PIPELINE_CONFIG
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": self.config["user_agent"]
        })
        self.visited_urls = set()
    
    def fetch_page(self, url: str) -> Optional[Dict]:
        """
        Fetch a single page and return HTML content with metadata.
        
        Args:
            url: URL to fetch
        
        Returns:
            Dict with html, url, http_status, crawl_time, timestamp, or None if failed
        """
        if url in self.visited_urls:
            return None
        
        try:
            logger.info(f"Fetching: {url}")
            response = self.session.get(
                url,
                timeout=self.config["timeout"],
                allow_redirects=True
            )
            
            self.visited_urls.add(url)
            
            crawl_time = datetime.now().isoformat()
            timestamp = datetime.now().timestamp()
            
            return {
                "url": response.url,  # Final URL after redirects
                "html": response.text,
                "http_status": response.status_code,
                "crawl_time": crawl_time,
                "timestamp": timestamp,
            }
        
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching {url}: {str(e)}")
            return None
    
    def find_internal_links(self, base_url: str, html: str) -> List[str]:
        """
        Extract internal links from HTML, prioritizing case study pages.
        
        Args:
            base_url: Base URL of the website
            html: HTML content
        
        Returns:
            List of internal URLs
        """
        soup = BeautifulSoup(html, 'html.parser')
        base_domain = urlparse(base_url).netloc
        internal_urls = []
        case_study_urls = []
        
        for link in soup.find_all('a', href=True):
            href = link['href']
            absolute_url = urljoin(base_url, href)
            parsed = urlparse(absolute_url)
            
            # Check if it's an internal link
            if parsed.netloc == base_domain:
                # Check for case study patterns
                href_lower = href.lower()
                if any(pattern in href_lower for pattern in CASE_STUDY_PATTERNS):
                    if absolute_url not in case_study_urls:
                        case_study_urls.append(absolute_url)
                elif absolute_url not in internal_urls:
                    internal_urls.append(absolute_url)
        
        # Prioritize case study URLs
        return case_study_urls + internal_urls[:self.config["max_pages_per_site"] - len(case_study_urls)]
    
    def crawl_website(self, website_url: str) -> List[Dict]:
        """
        Crawl a website: fetch homepage and discover internal pages.
        
        Args:
            website_url: Base URL of the website
        
        Returns:
            List of page data dictionaries
        """
        self.visited_urls.clear()
        pages_data = []
        
        # Normalize URL
        if not website_url.startswith(('http://', 'https://')):
            website_url = f"https://{website_url}"
        
        # Fetch homepage
        homepage_data = self.fetch_page(website_url)
        if not homepage_data:
            logger.warning(f"Failed to fetch homepage for {website_url}")
            return pages_data
        
        pages_data.append(homepage_data)
        
        # Find and fetch internal pages
        if homepage_data["http_status"] == 200:
            internal_links = self.find_internal_links(website_url, homepage_data["html"])
            
            for link in internal_links[:self.config["max_pages_per_site"] - 1]:
                page_data = self.fetch_page(link)
                if page_data:
                    pages_data.append(page_data)
                
                # Be respectful with delays
                time.sleep(1)
        
        logger.info(f"Crawled {len(pages_data)} pages from {website_url}")
        return pages_data


def crawl_websites(websites: List[str]) -> Dict[str, List[Dict]]:
    """
    Crawl multiple websites.
    
    Args:
        websites: List of website URLs
    
    Returns:
        Dict mapping website domain to list of page data
    """
    crawler = WebsiteCrawler()
    results = {}
    
    for website in websites:
        try:
            domain = urlparse(website if website.startswith('http') else f"https://{website}").netloc
            pages = crawler.crawl_website(website)
            results[domain] = pages
        except Exception as e:
            logger.error(f"Error crawling {website}: {str(e)}")
            # Get domain even if crawl failed
            try:
                domain = urlparse(website if website.startswith('http') else f"https://{website}").netloc
                results[domain] = []
            except:
                logger.error(f"Could not parse domain for {website}")
    
    return results


def crawl_websites(websites: list, run_id: str) -> dict:
    """
    Clean function for standalone runner.
    Crawls websites and saves raw HTML to data/raw/...
    
    Args:
        websites: List of website URLs
        run_id: Unique run identifier (timestamp string)
    
    Returns:
        Dict mapping website domain to list of page data (raw manifest)
    """
    from src.storage.local_s3 import LocalStorage
    from urllib.parse import urlparse
    from datetime import datetime
    
    logger.info(f"Starting crawl for run_id: {run_id}")
    storage = LocalStorage()
    
    # Convert run_id to timestamp if it's a string
    if isinstance(run_id, str):
        try:
            # Try parsing YYYYMMDD_HHMMSS format
            dt = datetime.strptime(run_id, "%Y%m%d_%H%M%S")
            timestamp = dt.timestamp()
        except:
            # Fallback to current timestamp
            timestamp = datetime.now().timestamp()
    else:
        timestamp = run_id
    
    # Crawl websites
    crawler = WebsiteCrawler()
    results = {}
    
    for website in websites:
        try:
            domain = urlparse(website if website.startswith('http') else f"https://{website}").netloc
            pages = crawler.crawl_website(website)
            
            # Save raw data immediately
            if pages:
                storage.save_raw_data(domain, pages, timestamp)
            
            results[domain] = pages
            logger.info(f"Crawled and saved {len(pages)} pages for {domain}")
        except Exception as e:
            logger.error(f"Error crawling {website}: {str(e)}")
            try:
                domain = urlparse(website if website.startswith('http') else f"https://{website}").netloc
                results[domain] = []
            except:
                logger.error(f"Could not parse domain for {website}")
    
    logger.info(f"Crawl complete: {len(results)} websites processed")
    return results

