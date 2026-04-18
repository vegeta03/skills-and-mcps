from pathlib import Path

from playwright.sync_api import sync_playwright

# Example: automating interaction with static HTML files using file:// URLs

html_file_path = Path("path/to/your/file.html").resolve()
file_url = html_file_path.as_uri()
artifacts_dir = Path("artifacts")
artifacts_dir.mkdir(exist_ok=True)

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1920, "height": 1080})

    page.goto(file_url)
    page.screenshot(path=str(artifacts_dir / "static_page.png"), full_page=True)

    page.click("text=Click Me")
    page.fill("#name", "John Doe")
    page.fill("#email", "john@example.com")
    page.click('button[type="submit"]')
    page.wait_for_timeout(500)

    page.screenshot(path=str(artifacts_dir / "after_submit.png"), full_page=True)
    browser.close()

print("Static HTML automation completed.")