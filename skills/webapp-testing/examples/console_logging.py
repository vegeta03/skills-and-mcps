from pathlib import Path

from playwright.sync_api import sync_playwright

# Example: capturing console logs during browser automation

url = "http://127.0.0.1:5173"  # Replace with your URL
artifacts_dir = Path("artifacts")
artifacts_dir.mkdir(exist_ok=True)

console_logs: list[str] = []

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1920, "height": 1080})

    def handle_console_message(message) -> None:
        entry = f"[{message.type}] {message.text}"
        console_logs.append(entry)
        print(f"Console: {entry}")

    page.on("console", handle_console_message)
    page.goto(url)
    page.wait_for_load_state("networkidle")
    page.click("text=Dashboard")
    page.wait_for_timeout(1000)
    browser.close()

log_path = artifacts_dir / "console.log"
log_path.write_text("\n".join(console_logs), encoding="utf-8")

print(f"\nCaptured {len(console_logs)} console messages")
print(f"Logs saved to: {log_path}")