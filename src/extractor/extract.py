"""
Content extraction and tagging module.
Extracts sections (navbar, footer, case_study) from HTML using heuristics.
"""

from bs4 import BeautifulSoup
from typing import Dict, List, Optional
from urllib.parse import urlparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.config import SECTION_KEYWORDS, CASE_STUDY_PATTERNS
from src.utils.logger import setup_logger

logger = setup_logger("extractor")


class ContentExtractor:
    """Extracts and tags content sections from HTML."""
    
    def __init__(self):
        self.section_keywords = SECTION_KEYWORDS
    
    def extract_text_from_element(self, element) -> str:
        """
        Extract clean text from an HTML element.
        
        Args:
            element: BeautifulSoup element
        
        Returns:
            Clean text content
        """
        if not element:
            return ""
        
        # Get text and clean it
        text = element.get_text(separator=' ', strip=True)
        # Remove extra whitespace
        text = ' '.join(text.split())
        return text
    
    def find_navbar(self, soup: BeautifulSoup) -> Optional[str]:
        """
        Find and extract navbar content.
        
        Args:
            soup: BeautifulSoup object
        
        Returns:
            Navbar text or None
        """
        # Try semantic HTML5 nav tag first
        nav = soup.find('nav')
        if nav:
            return self.extract_text_from_element(nav)
        
        # Try common class/id patterns
        for keyword in self.section_keywords["navbar"]:
            # Check by class
            element = soup.find(class_=lambda x: x and keyword.lower() in str(x).lower())
            if element:
                return self.extract_text_from_element(element)
            
            # Check by id
            element = soup.find(id=lambda x: x and keyword.lower() in str(x).lower())
            if element:
                return self.extract_text_from_element(element)
        
        # Try header tag
        header = soup.find('header')
        if header:
            return self.extract_text_from_element(header)
        
        return None
    
    def find_footer(self, soup: BeautifulSoup) -> Optional[str]:
        """
        Find and extract footer content.
        
        Args:
            soup: BeautifulSoup object
        
        Returns:
            Footer text or None
        """
        # Try semantic HTML5 footer tag first
        footer = soup.find('footer')
        if footer:
            return self.extract_text_from_element(footer)
        
        # Try common class/id patterns
        for keyword in self.section_keywords["footer"]:
            element = soup.find(class_=lambda x: x and keyword.lower() in str(x).lower())
            if element:
                return self.extract_text_from_element(element)
            
            element = soup.find(id=lambda x: x and keyword.lower() in str(x).lower())
            if element:
                return self.extract_text_from_element(element)
        
        return None
    
    def find_case_study(self, soup: BeautifulSoup, url: str) -> Optional[str]:
        """
        Find and extract case study content.
        
        Args:
            soup: BeautifulSoup object
            url: URL of the page
        
        Returns:
            Case study text or None
        """
        # Check URL patterns first
        url_lower = url.lower()
        if any(pattern in url_lower for pattern in CASE_STUDY_PATTERNS):
            # Extract main content
            main_content = soup.find('main') or soup.find('article') or soup.find('body')
            if main_content:
                return self.extract_text_from_element(main_content)
        
        # Try semantic tags with keywords
        for keyword in self.section_keywords["case_study"]:
            element = soup.find(class_=lambda x: x and keyword.lower() in str(x).lower())
            if element:
                return self.extract_text_from_element(element)
            
            element = soup.find(id=lambda x: x and keyword.lower() in str(x).lower())
            if element:
                return self.extract_text_from_element(element)
        
        # Try article or main tags
        article = soup.find('article')
        if article:
            return self.extract_text_from_element(article)
        
        return None
    
    def extract_sections(self, html: str, url: str) -> Dict[str, str]:
        """
        Extract all sections from HTML.
        
        Args:
            html: HTML content
            url: URL of the page
        
        Returns:
            Dict with section names as keys and content as values
        """
        soup = BeautifulSoup(html, 'html.parser')
        
        sections = {
            "navbar": "",
            "footer": "",
            "homepage": "",
            "case_study": "",
        }
        
        # Extract navbar
        navbar_text = self.find_navbar(soup)
        if navbar_text:
            sections["navbar"] = navbar_text
        
        # Extract footer
        footer_text = self.find_footer(soup)
        if footer_text:
            sections["footer"] = footer_text
        
        # Determine if this is homepage or case study
        url_lower = url.lower()
        is_case_study = any(pattern in url_lower for pattern in CASE_STUDY_PATTERNS)
        
        if is_case_study:
            case_study_text = self.find_case_study(soup, url)
            if case_study_text:
                sections["case_study"] = case_study_text
        else:
            # Extract homepage content (main content area)
            main_content = soup.find('main') or soup.find('article')
            if not main_content:
                # Fallback to body, excluding nav and footer
                body = soup.find('body')
                if body:
                    # Clone and remove nav/footer
                    body_copy = BeautifulSoup(str(body), 'html.parser')
                    for tag in body_copy.find_all(['nav', 'footer', 'header']):
                        tag.decompose()
                    main_content = body_copy
        
            if main_content:
                sections["homepage"] = self.extract_text_from_element(main_content)
        
        return sections


def extract_from_pages(pages_data: List[Dict]) -> List[Dict[str, str]]:
    """
    Extract sections from multiple pages.
    
    Args:
        pages_data: List of page data dicts with html and url
    
    Returns:
        List of extracted sections
    """
    extractor = ContentExtractor()
    extracted_sections = []
    
    for page in pages_data:
        try:
            html = page.get("html", "")
            url = page.get("url", "")
            
            if not html:
                continue
            
            sections = extractor.extract_sections(html, url)
            
            # Add metadata
            sections["url"] = url
            sections["http_status"] = page.get("http_status", 0)
            sections["crawl_timestamp"] = page.get("timestamp", 0)
            
            extracted_sections.append(sections)
        
        except Exception as e:
            logger.error(f"Error extracting from {page.get('url', 'unknown')}: {str(e)}")
            continue
    
    return extracted_sections


def extract_sections(raw_manifest: dict, run_id: str) -> dict:
    """
    Clean function for standalone runner.
    Extracts sections from raw HTML data.
    
    Args:
        raw_manifest: Dict mapping website domain to list of page data
        run_id: Unique run identifier
    
    Returns:
        Dict mapping website domain to list of extracted sections
    """
    logger.info(f"Starting extraction for run_id: {run_id}")
    
    extracted_manifest = {}
    
    for domain, pages_data in raw_manifest.items():
        if not pages_data:
            logger.warning(f"No pages data for {domain}, skipping extraction")
            extracted_manifest[domain] = []
            continue
        
        try:
            extracted_sections = extract_from_pages(pages_data)
            extracted_manifest[domain] = extracted_sections
            logger.info(f"Extracted sections from {len(extracted_sections)} pages for {domain}")
        except Exception as e:
            logger.error(f"Error extracting from {domain}: {str(e)}")
            extracted_manifest[domain] = []
    
    logger.info(f"Extraction complete: {len(extracted_manifest)} websites processed")
    return extracted_manifest

