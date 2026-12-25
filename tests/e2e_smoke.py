"""Smoke test visual/funcional opcional usando o Microsoft Edge instalado.

Requer `pip install playwright`, backend servindo frontend/dist na porta 8000.
Uso: python tests/e2e_smoke.py
"""
from pathlib import Path
import re

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "http://127.0.0.1:8000"


def wait_for_app(page) -> None:
    page.wait_for_load_state("networkidle")
    page.locator(".maplibregl-canvas").wait_for(state="visible", timeout=30000)
    page.wait_for_timeout(1200)


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(
        channel="msedge",
        headless=True,
        args=["--enable-unsafe-swiftshader", "--use-angle=swiftshader"],
    )
    page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(BASE_URL)
    wait_for_app(page)
    page.get_by_text("5.571", exact=True).wait_for()
    page.screenshot(path=ROOT / "assets" / "home-desktop.png", full_page=True)

    page.get_by_label("Selecionar estado").select_option("SP")
    page.get_by_text("Municípios · SP", exact=True).wait_for(timeout=30000)
    page.get_by_text("Carregando malha oficial", exact=True).wait_for(state="hidden", timeout=60000)
    page.wait_for_timeout(2000)
    page.screenshot(path=ROOT / "assets" / "state-sp-desktop.png", full_page=True)
    canvas = page.locator(".maplibregl-canvas").first
    bounds = canvas.bounding_box()
    assert bounds
    canvas.click(position={"x": bounds["width"] * 0.52, "y": bounds["height"] * 0.55})
    page.wait_for_url(re.compile(r"/municipio/\d{7}$"), timeout=30000)
    page.get_by_text("Ficha municipal · Brasil", exact=False).wait_for()
    selected_url = page.url

    page.goto(f"{BASE_URL}/municipio/3550308")
    page.wait_for_load_state("networkidle")
    page.get_by_role("heading", name="São Paulo", exact=True).wait_for()
    page.get_by_text("IBGE 3550308", exact=False).first.wait_for()

    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(BASE_URL)
    wait_for_app(page)
    metrics = page.evaluate("({viewport: innerWidth, content: document.documentElement.scrollWidth})")
    assert metrics["content"] <= metrics["viewport"], f"Overflow móvel: {metrics}"
    page.screenshot(path=ROOT / "assets" / "home-mobile.png", full_page=True)

    page.locator('input[aria-label="Buscar município"]').first.fill("3550308")
    result = page.get_by_role("button").filter(has_text="São Paulo").filter(has_text="3550308").first
    result.wait_for(timeout=15000)
    result.click()
    page.wait_for_url(re.compile(r"/municipio/3550308$"))
    page.get_by_role("heading", name="São Paulo", exact=True).wait_for()
    page.screenshot(path=ROOT / "assets" / "municipality-mobile.png", full_page=True)

    page.set_viewport_size({"width": 1440, "height": 1000})
    for route, heading in [
        ("/vulnerabilidade", "Vulnerabilidade climática"),
        ("/resiliencia", "Natureza como infraestrutura climática"),
        ("/observatorio", "Compare territórios. Investigue padrões."),
        ("/central-de-dados", "Central de dados"),
        ("/metodologia", "Metodologia e limites"),
    ]:
        page.goto(BASE_URL + route)
        page.wait_for_load_state("networkidle")
        page.get_by_role("heading", name=heading, exact=True).wait_for()
        metrics = page.evaluate("({viewport: innerWidth, content: document.documentElement.scrollWidth})")
        assert metrics["content"] <= metrics["viewport"], f"Overflow em {route}: {metrics}"

    page.goto(f"{BASE_URL}/central-de-dados")
    page.get_by_role("button", name="Coletar agora").first.click()
    page.get_by_text("Informe o token administrativo", exact=False).wait_for()

    assert not errors, f"Erros JavaScript: {errors}"
    print({
        "status": "success",
        "map_click": selected_url,
        "municipality_search": "3550308",
        "routes": 7,
        "mobile_overflow": False,
        "javascript_errors": errors,
    })
    browser.close()
