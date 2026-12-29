import argparse
import csv
import io
import zipfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def verify(url, channel, directory):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=channel)
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url.rstrip("/") + "/quality")
        expect(page.get_by_role("heading", name="Analisis baru")).to_be_visible()
        directory.mkdir(exist_ok=True, parents=True)
        page.screenshot(path=str(directory / "workspace.png"), full_page=True)
        page.get_by_role("button", name="Logistik").click()
        expect(page.locator("#resultTitle")).to_have_text(
            "logistics.csv", timeout=60000
        )
        page.get_by_role("button", name="Validasi", exact=True).click()
        expect(page.locator("#detail")).to_contain_text("isolation_forest")
        with page.expect_download() as download:
            page.locator("#download").click()
        with zipfile.ZipFile(download.value.path()) as archive:
            assert "summary.json" in archive.namelist()
            records = list(
                csv.reader(io.StringIO(archive.read("cleaned_data.csv").decode()))
            )
            assert len(records) == 14
        page.get_by_role("button", name="Grafik", exact=True).click()
        expect(page.locator("#detail img")).to_be_visible()
        page.get_by_role("button", name="Riwayat", exact=True).click()
        page.locator("#historyList button").first.click()
        expect(page.locator("#resultTitle")).to_have_text("logistics.csv")
        page.set_viewport_size({"width": 390, "height": 844})
        page.locator("#file").set_input_files(
            {
                "name": "custom.csv",
                "mimeType": "text/csv",
                "buffer": b"item;value\nA;1\nA;1\nB;2\n",
            }
        )
        page.locator("#delimiter").select_option(";")
        page.locator("#run").click()
        expect(page.locator("#resultTitle")).to_have_text("custom.csv", timeout=60000)
        page.get_by_role("button", name="Data bersih", exact=True).click()
        expect(page.locator("#detail tbody tr")).to_have_count(2)
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        )
        page.screenshot(path=str(directory / "mobile.png"), full_page=True)
        page.locator("#file").set_input_files(
            {"name": "bad.csv", "mimeType": "text/csv", "buffer": b"x;x\n1;2\n"}
        )
        page.locator("#run").click()
        expect(page.locator("#status")).to_contain_text("header unik")
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8765")
    parser.add_argument("--channel", default="chrome")
    parser.add_argument("--output", type=Path, default=Path("outputs/demo"))
    args = parser.parse_args()
    verify(args.url, args.channel, args.output)
