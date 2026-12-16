"""Synthetic local admin navigation probe. Requires a test server at 127.0.0.1:5079.
Run with Playwright available on PYTHONPATH. Never points at production.
"""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

output = Path('/tmp/admin-phase1-browser')
output.mkdir(exist_ok=True)
results = []
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless=True)
    for width in [1440, 390]:
        context = browser.new_context(viewport={'width': width, 'height': 900}, reduced_motion='reduce')
        page = context.new_page()
        page.goto('http://127.0.0.1:5079/admin/login')
        page.locator('[name=username]').fill('synthetic')
        page.locator('[name=password]').fill('local-only-browser-test')
        page.get_by_role('button', name='Accedi', exact=True).click()
        page.wait_for_url('**/admin')
        for section in ['editions', 'withdrawals', 'payments', 'open-days', 'birth-series']:
            page.goto('http://127.0.0.1:5079/admin?course_section=' + section)
            assert page.locator('#admin-corsi').is_visible(), section
            active = page.locator('nav[aria-label="Sezioni corsi"] [aria-current="page"]')
            assert 'course_section=' + section in active.get_attribute('href')
            dimensions = page.evaluate('({width: innerWidth, scroll: document.documentElement.scrollWidth})')
            assert dimensions['scroll'] <= dimensions['width'], (section, dimensions)
            page.screenshot(path=str(output / f'{section}-{width}.png'))
            results.append({'width': width, 'section': section, 'panelVisible': True, 'overflow': False})
        page.goto('http://127.0.0.1:5079/admin?course_section=payments&tipo_corso=bls-d&corso_id=1#admin-corsi')
        # A keyboard course-type change must clear the old Corso selection.
        select = page.locator('#admin-course-type-filter')
        select.focus()
        with page.expect_navigation():
            select.press('b')
            select.press('ArrowDown')
            select.press('Enter')
        assert 'corso_id=1' not in page.url, page.url
        assert page.locator('[name=corso_id]').input_value() == ''
        results.append({'width': width, 'keyboardTypeChangeClearsEdition': True})
        page.goto('http://127.0.0.1:5079/admin?course_section=payments&corso_id=1#admin-corsi')
        reset = page.get_by_role('link', name='Mostra tutte', exact=True)
        reset.focus()
        with page.expect_navigation():
            reset.press('Enter')
        assert 'course_section=payments' in page.url and 'corso_id=' not in page.url
        assert page.locator('#admin-corsi').is_visible()
        for edition in [1, 3]:
            page.goto(f'http://127.0.0.1:5079/admin?course_section=payments&corso_id={edition}#admin-corsi')
            with page.expect_navigation():
                page.get_by_role('link', name='Percorsi nascita 9+1', exact=False).click()
            assert 'corso_id=' not in page.url
            expect(page.get_by_text('Percorso sintetico 9+1', exact=True)).to_be_visible()
        page.goto('http://127.0.0.1:5079/admin')
        page.goto('http://127.0.0.1:5079/admin#admin-percorsi-accompagnamento')
        page.wait_for_url('**course_section=birth-series#admin-percorsi-accompagnamento')
        expect(page.get_by_text('Percorso sintetico 9+1', exact=True)).to_be_visible()
        page.goto('http://127.0.0.1:5079/admin#admin-nuovo-corso')
        assert page.locator('#admin-nuovo-corso').is_visible()
        page.goto('http://127.0.0.1:5079/admin#admin-archivio-corsi')
        assert page.locator('#admin-archivio-corsi').is_visible()
        results.append({'width': width, 'resetPreservesSection': True, 'paidAndOpenDayToSeries': True, 'legacyBirthHash': True, 'createArchiveHashes': True})
        context.close()
    browser.close()
(output / 'results.json').write_text(json.dumps(results, indent=2))
print(json.dumps(results, indent=2))
