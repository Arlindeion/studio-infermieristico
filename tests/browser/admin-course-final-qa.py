"""Browser acceptance against admin-course-fixture.py on loopback5080 only."""
from playwright.sync_api import sync_playwright
from pathlib import Path
out=Path('/tmp/admin-phase6-browser');out.mkdir(exist_ok=True)
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless=True)
 import os
 for w in [int(os.environ.get('QA_WIDTH', '1440'))]:
  page=b.new_page(viewport={'width':w,'height':900},reduced_motion='reduce')
  page.goto('http://127.0.0.1:5080/admin/login');page.locator('[name=username]').fill('synthetic');page.locator('[name=password]').fill('local-only-browser-test');page.get_by_role('button',name='Accedi',exact=True).click()
  page.goto('http://127.0.0.1:5080/admin/pratica/IscrizioneCorso/1')
  print(page.locator('[data-receipt-open]').count())
  if page.locator('[data-receipt-open]').count():
   page.locator('[data-receipt-open]').first.click();page.screenshot(path=str(out/f'popup-{w}.png'));page.keyboard.press('Escape');page.locator('[data-receipt-open]').first.click();page.locator('dialog[open] [name=method]').select_option('POS');page.locator('dialog[open] button[value=settle]').click();page.get_by_text('Correggi operazione #',exact=False).first.click();page.locator('[name=reason]').first.fill('Correzione sintetica QA');page.get_by_role('button',name='Registra correzione').first.click();page.screenshot(path=str(out/f'correction-{w}.png'))
  page.goto('http://127.0.0.1:5080/admin?course_section=open-days');form=page.locator('form[action*="/esito"]').first;form.locator('[name=outcome]').select_option('iscritta');form.locator('[name=series_id]').select_option('');form.locator('[value=associate]').click();page.goto('http://127.0.0.1:5080/admin?course_section=birth-series');
  if page.locator('summary').filter(has_text='Famiglia sintetica').count():page.locator('summary').filter(has_text='Famiglia sintetica').first.click()
  form=page.locator('form[action*="/esito"]').first;form.locator('[name=series_id]').select_option('1');form.locator('[value=calendar]' if w==1440 else '[value=associate]').click();page.screenshot(path=str(out/f'association-{w}.png'))
  page.goto('http://127.0.0.1:5080/admin/recuperi');page.screenshot(path=str(out/f'recovery-{w}.png'))
  page.goto('http://127.0.0.1:5080/recupero-corso/synthetic-recovery-browser');page.locator('h1').scroll_into_view_if_needed();page.screenshot(path=str(out/f'private-recovery-{w}.png'))
  page.close()
 b.close()
