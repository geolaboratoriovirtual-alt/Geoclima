import os

from playwright.sync_api import sync_playwright

BASE_URL = os.environ.get('GEOCLIMA_E2E_URL', 'http://127.0.0.1:8000').rstrip('/')


def formatted_population(value: int) -> str:
    return f'{value:,}'.replace(',', '.')


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(
        channel='msedge',
        headless=True,
        args=['--enable-unsafe-swiftshader', '--use-angle=swiftshader'],
    )
    page = browser.new_page(viewport={'width': 1440, 'height': 1000})
    errors: list[str] = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    sao_paulo = page.request.get(f'{BASE_URL}/api/v1/local-data/municipalities/3550308').json()
    rio = page.request.get(f'{BASE_URL}/api/v1/local-data/municipalities/3304557').json()
    assert sao_paulo['population'] and sao_paulo['vegetation_available'] and rio['population']
    sao_paulo_value = formatted_population(sao_paulo['population']['value'])
    rio_value = formatted_population(rio['population']['value'])

    page.goto(f'{BASE_URL}/municipio/3550308', wait_until='domcontentloaded')
    page.get_by_role('heading', name='São Paulo', exact=True).wait_for(timeout=60000)
    page.get_by_text(sao_paulo_value, exact=True).first.wait_for(timeout=60000)
    page.get_by_role('button', name='Mostrar vegetação e uso').click(timeout=60000)
    page.get_by_text('Verde: vegetação natural dominante', exact=False).wait_for(timeout=60000)
    page.get_by_role('button', name='Comparar município', exact=True).click()
    page.get_by_label('Buscar município').first.fill('3304557')
    page.get_by_role('button').filter(has_text='Rio de Janeiro').filter(has_text='3304557').first.click(timeout=60000)
    page.get_by_role('heading', name='Rio de Janeiro', exact=True).wait_for(timeout=60000)
    page.get_by_text(rio_value, exact=True).first.wait_for(timeout=60000)
    page.get_by_role('button', name='Comparar município', exact=True).click()
    page.get_by_role('button', name='Comparar municípios', exact=True).click()
    page.get_by_text('População estimada · 2026', exact=True).wait_for(timeout=60000)
    page.get_by_text(sao_paulo_value, exact=True).wait_for(timeout=60000)
    page.get_by_text(rio_value, exact=True).wait_for(timeout=60000)

    page.set_viewport_size({'width': 390, 'height': 844})
    page.goto(f'{BASE_URL}/municipio/3550308', wait_until='domcontentloaded')
    page.get_by_role('heading', name='São Paulo', exact=True).wait_for(timeout=60000)
    page.get_by_text(sao_paulo_value, exact=True).first.wait_for(timeout=60000)
    page.get_by_role('button', name='Mostrar vegetação e uso').click(timeout=60000)
    page.get_by_text('Verde: vegetação natural dominante', exact=False).wait_for(timeout=60000)
    widths = page.evaluate('({viewport: innerWidth, content: document.documentElement.scrollWidth})')
    assert widths['content'] <= widths['viewport'], widths
    population_width = page.get_by_text(sao_paulo_value, exact=True).first.evaluate('(e) => ({content: e.scrollWidth, available: e.clientWidth})')
    assert population_width['content'] <= population_width['available'], population_width
    assert not errors, errors
    print({'status': 'success', 'municipios': ['3550308', '3304557'], 'vegetacao': 'carregada', 'largura_mobile': widths, 'erros_js': errors})
    browser.close()
