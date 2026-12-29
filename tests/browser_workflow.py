import argparse
import io
import json
import zipfile
from pathlib import Path

import pandas as pd
from playwright.sync_api import expect, sync_playwright


def verify(url, output, channel="chrome"):
    output.mkdir(exist_ok=True, parents=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=channel)
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(url)
        step = lambda name: page.locator("#steps").get_by_role("button", name=name)
        run = page.locator("#execute")
        expect(run).to_be_disabled()
        page.screenshot(path=str(output / "workflow.png"), full_page=True)
        page.locator("#iris").click()
        expect(run).to_be_enabled()
        step("Eksplorasi").click()
        page.locator("#chartKind").select_option("histogram")
        page.locator("#addPlot").click()
        step("Model & evaluasi").click()
        page.locator("#task").select_option("classification")
        page.locator("#evaluation").select_option("cv3")
        page.locator("#compare").get_by_label("Decision tree", exact=True).check()
        expect(run).to_be_enabled()
        run.click()
        expect(page.locator("#resultBody")).to_contain_text("F1 macro", timeout=60000)
        expect(page.locator("#resultBody")).to_contain_text("Confusion matrix")
        expect(page.locator("#resultBody")).to_contain_text("Perbandingan model")
        with page.expect_download() as saved:
            page.locator("#save").click()
        saved_recipe = Path(saved.value.path()).read_bytes()
        with page.expect_download() as download:
            page.locator("#zip").click()
        with zipfile.ZipFile(download.value.path()) as archive:
            truth = json.loads(archive.read("report.json"))
            assert truth["assessed_rows"] == 150
            assert len(pd.read_csv(archive.open("predictions.csv"))) == 150
        page.locator("#recipeFile").set_input_files(
            {
                "name": "workflow.json",
                "mimeType": "application/json",
                "buffer": saved_recipe,
            }
        )
        expect(page.locator("#notice")).to_have_text("Resep dimuat.")
        expect(run).to_be_enabled()
        run.click()
        expect(page.locator("#resultBody")).to_contain_text("F1 macro", timeout=60000)
        with page.expect_download() as download:
            page.locator("#zip").click()
        with zipfile.ZipFile(download.value.path()) as archive:
            assert truth == json.loads(archive.read("report.json"))
        step("Dataset").click()
        page.locator("#fileInput").set_input_files(
            {
                "name": "numeric.csv",
                "mimeType": "text/csv",
                "buffer": b"a;b\n1;5\n2;7\n3;8\n4;10\n5;12\n6;15",
            }
        )
        expect(page.locator("#subtitle")).to_contain_text("numeric.csv")
        page.locator("#filterPanel summary").click()
        page.locator("#filterMethod").select_option("above")
        page.locator("#filterValue").fill("1")
        page.locator("#addFilter").click()
        expect(page.locator("#checkText")).to_contain_text("5 baris")
        step("Preprocessing").click()
        expect(page.locator("#prep-encoding")).to_be_disabled()
        expect(page.locator("#prep-scale")).to_be_enabled()
        page.get_by_text("Pengaturan per kolom", exact=True).click()
        page.locator("#custom-scale").select_option("minmax")
        page.locator("#reductionMethod").select_option("pca2")
        expect(run).to_be_enabled()
        run.click()
        expect(page.locator("#resultBody")).to_contain_text("PC2")
        step("Dataset").click()
        workbook = io.BytesIO()
        with pd.ExcelWriter(workbook, engine="openpyxl") as writer:
            pd.DataFrame({"note": ["info"]}).to_excel(
                writer, sheet_name="Intro", index=False
            )
            pd.DataFrame({"group": ["A", "A", "B", "B"], "x": [1, 2, 3, 4]}).to_excel(
                writer, sheet_name="Analysis", index=False
            )
        page.locator("#fileInput").set_input_files(
            {
                "name": "multi.xlsx",
                "mimeType": "application/octet-stream",
                "buffer": workbook.getvalue(),
            }
        )
        expect(page.locator("#subtitle")).to_contain_text("Intro")
        page.locator("#sheet").select_option("Analysis")
        expect(page.locator("#subtitle")).to_contain_text("Analysis")
        step("Preprocessing").click()
        expect(page.locator("#prep-encoding")).to_be_enabled()
        page.locator("#prep-encoding").select_option("ordinal")
        page.set_viewport_size({"width": 390, "height": 844})
        expect(run).to_be_enabled()
        run.click()
        expect(page.locator("#resultBody")).to_contain_text("Statistik sumber")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path=str(output / "workflow-mobile.png"), full_page=True)
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8765")
    parser.add_argument("--output", type=Path, default=Path("outputs/demo"))
    parser.add_argument("--channel", default="chrome")
    args = parser.parse_args()
    verify(args.url, args.output, args.channel)
