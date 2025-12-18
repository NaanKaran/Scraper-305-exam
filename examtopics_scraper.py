#!/usr/bin/env python3
"""
ExamTopics AZ-305 Scraper
Automates scraping of protected content from ExamTopics AZ-305 pages.
"""

import asyncio
import os
from pathlib import Path
from typing import List, Optional

from dotenv import load_dotenv
from playwright.async_api import async_playwright
from PyPDF2 import PdfMerger
import logging

# Load environment variables from .env (if present)
load_dotenv()

# Configuration (use environment variables when available)
USERNAME = os.getenv("EXAM_USERNAME", "your_username_here")
PASSWORD = os.getenv("EXAM_PASSWORD", "your_password_here")
BASE_URL = os.getenv("EXAM_BASE_URL", "https://www.examtopics.com")
LOGIN_URL = f"{BASE_URL}/login/"
Exam_Paper = os.getenv("EXAM_PAPER", "az-305")
page_count = int(os.getenv("EXAM_PAGE_COUNT", "6"))
EXAM_BASE_URL = f"{BASE_URL}/exams/microsoft/{Exam_Paper}/view/"
CUSTOM_VIEW_URL = f"{BASE_URL}/exams/microsoft/{Exam_Paper}/custom-view/"
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", "examtopics_output"))
FINAL_PDF = f"{Exam_Paper}_Complete_Exam.pdf"

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class ExamTopicsScraper:
    def __init__(self):
        self.browser = None
        self.context = None
        self.page = None
        self.output_dir = OUTPUT_DIR
        self.output_dir.mkdir(exist_ok=True)
        
    async def initialize_browser(self):
        """Initialize Playwright browser with necessary settings."""
        playwright = await async_playwright().start()
        self.browser = await playwright.chromium.launch(
            headless=True,  # Set to True for headless operation
            args=['--no-sandbox', '--disable-dev-shm-usage', '--disable-blink-features=AutomationControlled']
        )
        self.context = await self.browser.new_context(
            viewport={'width': 1920, 'height': 1080},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        )
        # Set longer timeout
        self.context.set_default_timeout(60000)  # 60 seconds
        self.page = await self.context.new_page()
        
    async def login(self):
        """Login to ExamTopics using provided credentials."""
        logger.info("Attempting to login...")
        
        try:
            # Try to navigate to login page with retries
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    logger.info(f"Navigation attempt {attempt + 1}/{max_retries}")
                    await self.page.goto(LOGIN_URL, wait_until='domcontentloaded', timeout=60000)
                    await self.page.wait_for_timeout(3000)
                    break
                except Exception as e:
                    if attempt == max_retries - 1:
                        raise e
                    logger.warning(f"Navigation attempt {attempt + 1} failed: {str(e)}")
                    await self.page.wait_for_timeout(5000)
            
            logger.info("Login page loaded successfully")
            
            # Wait for login form to be visible
            await self.page.wait_for_selector('input[name="email"]', timeout=30000)
            
            # Fill login form
            await self.page.fill('input[name="email"]', USERNAME)
            await self.page.fill('input[name="password"]', PASSWORD)
            
            logger.info("Credentials filled, submitting form...")
            
            # Click login button
            await self.page.click('button[type="submit"]')
            await self.page.wait_for_timeout(5000)
            
            # Check if login was successful by looking for common post-login elements
            current_url = self.page.url
            logger.info(f"Current URL after login: {current_url}")
            
            if "dashboard" in current_url.lower() or "exams" in current_url.lower() or "profile" in current_url.lower():
                logger.info("Login successful!")
                return True
            elif "login" in current_url.lower():
                logger.error("Still on login page - credentials may be incorrect")
                return False
            else:
                # Try to navigate to an exam page to verify login
                test_url = f"{EXAM_BASE_URL}1/"
                await self.page.goto(test_url, timeout=30000)
                if "login" not in self.page.url.lower():
                    logger.info("Login verified - can access exam pages")
                    return True
                else:
                    logger.error("Login failed - redirected back to login")
                    return False
                
        except Exception as e:
            logger.error(f"Login error: {str(e)}")
            return False
    
    async def configure_session_settings(self):
        """Configure session settings to show 50 questions per page."""
        logger.info("Configuring session settings...")
        
        try:
            # Navigate to custom view page
            await self.page.goto(CUSTOM_VIEW_URL, wait_until='domcontentloaded', timeout=60000)
            await self.page.wait_for_timeout(3000)
            
            # Wait for the question count slider to be visible
            await self.page.wait_for_selector('#QuestionCount', timeout=30000)
            
            # Set the slider to maximum value (50)
            await self.page.evaluate("""
                const slider = document.querySelector('#QuestionCount');
                slider.value = '50';
                slider.dispatchEvent(new Event('input', { bubbles: true }));
                updatePerPageInput('50');
            """)
            
            logger.info("Set question count to 50")
            await self.page.wait_for_timeout(1000)
            
            # Click the save button
            await self.page.click('button[type="submit"]:has-text("Set Session Settings")')
            await self.page.wait_for_timeout(3000)
            
            logger.info("Session settings saved successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to configure session settings: {str(e)}")
            return False
    
    async def reveal_all_solutions(self):
        """Click all 'Reveal Solution' buttons on the current page."""
        try:
            # Wait for page to load completely
            await self.page.wait_for_timeout(3000)
            
            # Find all reveal solution buttons
            reveal_buttons = await self.page.query_selector_all('a.reveal-solution')
            logger.info(f"Found {len(reveal_buttons)} reveal solution buttons")
            
            # Click each button and wait for solution to appear
            for i, button in enumerate(reveal_buttons):
                try:
                    # Scroll button into view
                    await button.scroll_into_view_if_needed()
                    await self.page.wait_for_timeout(500)
                    
                    # Click the button
                    await button.click()
                    logger.info(f"Clicked reveal button {i+1}/{len(reveal_buttons)}")
                    
                    # Wait for solution to load
                    await self.page.wait_for_timeout(1000)
                    
                except Exception as e:
                    logger.warning(f"Failed to click reveal button {i+1}: {str(e)}")
                    continue
            
            # Wait additional time for all solutions to fully load
            await self.page.wait_for_timeout(3000)
            logger.info("All solutions revealed")
            
        except Exception as e:
            logger.error(f"Error revealing solutions: {str(e)}")
    
    async def save_page_as_pdf(self, page_num):
        """Save the current page as PDF."""
        try:
            pdf_path = self.output_dir / f"page_{page_num:02d}.pdf"
            
            # Generate PDF with full page content
            await self.page.pdf(
                path=str(pdf_path),
                format='A4',
                print_background=True,
                margin={'top': '0.5in', 'bottom': '0.5in', 'left': '0.5in', 'right': '0.5in'}
            )
            
            logger.info(f"Saved page {page_num} as PDF: {pdf_path}")
            return str(pdf_path)
            
        except Exception as e:
            logger.error(f"Failed to save page {page_num} as PDF: {str(e)}")
            return None
    
    async def scrape_page(self, page_num):
        """Scrape a single exam page."""
        url = f"{EXAM_BASE_URL}{page_num}/"
        logger.info(f"Scraping page {page_num}: {url}")
        
        try:
            # Navigate to the page
            await self.page.goto(url, wait_until='networkidle')
            await self.page.wait_for_timeout(2000)
            
            # Check if page loaded successfully
            if "404" in await self.page.title() or "Not Found" in await self.page.content():
                logger.warning(f"Page {page_num} not found, skipping...")
                return None
            
            # Reveal all solutions
            await self.reveal_all_solutions()
            
            # Save as PDF
            pdf_path = await self.save_page_as_pdf(page_num)
            return pdf_path
            
        except Exception as e:
            logger.error(f"Failed to scrape page {page_num}: {str(e)}")
            return None
    
    async def scrape_all_pages(self):
        """Scrape all pages from 1 to 58."""
        pdf_files: List[str] = []

        for page_num in range(1, page_count + 1):
            try:
                pdf_path = await self.scrape_page(page_num)
                if pdf_path:
                    pdf_files.append(pdf_path)

                # Small delay between pages to be respectful
                await self.page.wait_for_timeout(1000)

            except Exception as e:
                logger.error(f"Error processing page {page_num}: {str(e)}")
                continue

        return pdf_files
    
    def merge_pdfs(self, pdf_files):
        """Merge all PDF files into a single document."""
        try:
            logger.info(f"Merging {len(pdf_files)} PDF files...")
            
            merger = PdfMerger()
            
            # Sort files to ensure correct order
            pdf_files.sort()
            
            for pdf_file in pdf_files:
                if os.path.exists(pdf_file):
                    merger.append(pdf_file)
                    logger.info(f"Added {pdf_file} to merger")
                else:
                    logger.warning(f"PDF file not found: {pdf_file}")
            
            # Write merged PDF
            final_path = self.output_dir / FINAL_PDF
            with open(final_path, 'wb') as output_file:
                merger.write(output_file)
            
            merger.close()
            logger.info(f"Successfully created merged PDF: {final_path}")
            
            # Cleanup individual PDFs (optional)
            self.cleanup_individual_pdfs(pdf_files)
            
            return str(final_path)
            
        except Exception as e:
            logger.error(f"Failed to merge PDFs: {str(e)}")
            return None
    
    def cleanup_individual_pdfs(self, pdf_files):
        """Remove individual PDF files after merging."""
        try:
            for pdf_file in pdf_files:
                if os.path.exists(pdf_file):
                    os.remove(pdf_file)
                    logger.info(f"Cleaned up: {pdf_file}")
        except Exception as e:
            logger.warning(f"Failed to cleanup some PDF files: {str(e)}")
    
    async def close(self):
        """Close browser and cleanup resources."""
        if self.browser:
            await self.browser.close()
    
    async def run(self):
        """Main execution method."""
        try:
            # Initialize browser
            await self.initialize_browser()
            
            # Login
            if not await self.login():
                logger.error("Failed to login. Please check your credentials.")
                return False
            
            # Configure session settings
            if not await self.configure_session_settings():
                logger.error("Failed to configure session settings.")
                return False
            
            # Scrape all pages
            logger.info("Starting to scrape all pages...")
            pdf_files = await self.scrape_all_pages()
            
            if not pdf_files:
                logger.error("No PDF files were created successfully")
                return False
            
            # Merge PDFs
            final_pdf = self.merge_pdfs(pdf_files)
            
            if final_pdf:
                logger.info(f"✅ Successfully completed! Final PDF: {final_pdf}")
                return True
            else:
                logger.error("Failed to create final merged PDF")
                return False
                
        except Exception as e:
            logger.error(f"Unexpected error: {str(e)}")
            return False
        
        finally:
            await self.close()


async def main():
    """Main entry point."""
    # Validate credentials
    missing = []
    if USERNAME in (None, "", "your_username_here"):
        missing.append("EXAM_USERNAME")
    if PASSWORD in (None, "", "your_password_here"):
        missing.append("EXAM_PASSWORD")

    if missing:
        print("❌ Missing credentials. Please set the following environment variables (or add them to a .env file):")
        for k in missing:
            print(f" - {k}")
        print("See .env.template for an example. Exiting.")
        return

    print("🚀 Starting ExamTopics AZ-305 Scraper...")
    print(f"📁 Output directory: {OUTPUT_DIR}")
    print(f"📄 Final PDF will be: {OUTPUT_DIR / FINAL_PDF}")

    scraper = ExamTopicsScraper()
    success = await scraper.run()

    if success:
        print("✅ Scraping completed successfully!")
    else:
        print("❌ Scraping failed. Check the logs for details.")


if __name__ == "__main__":
    # Do not perform automated package installation from the script.
    # Instead, guide the user to install required packages so they can review/approve changes.
    try:
        import playwright  # type: ignore
        import PyPDF2  # type: ignore
    except ImportError:
        print("❌ Required packages are not installed.")
        print("Install them with:")
        print("\n    pip install -r requirements.txt\n    playwright install chromium\n")
        raise SystemExit(1)

    asyncio.run(main())