# ExamTopics AZ-305 Scraper

This project scrapes ExamTopics pages for a given exam and merges them into a single PDF.

Setup

1. Create a `.env` file from the template and fill in your credentials:

   cp .env.template .env
   # Edit .env and set EXAM_USERNAME and EXAM_PASSWORD

2. Install Python dependencies and Playwright browser:

```bash
pip install -r requirements.txt
playwright install chromium
```

Usage

```bash
python examtopics_scraper.py
```

Files

- `examtopics_scraper.py`: Main scraper script. Loads credentials from environment variables.
- `requirements.txt`: Python dependencies.
- `.env.template`: Example environment variables (do not commit real `.env`).
- `examtopics_output/`: Default output directory for PDFs (ignored by git).

Git / Push to GitHub

1. Initialize git (if not already):

```bash
git init
git add .
git commit -m "Initial scraper with .env support and README"
```

2. Add remote and push:

```bash
git remote add origin <your-repo-url>
git branch -M main
git push -u origin main
```

Security

Do not commit your real `.env` file or credentials.
