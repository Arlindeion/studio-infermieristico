from playwright.sync_api import sync_playwright
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless=True)
 for w in [1440,390]:
  page=b.new_page(viewport={'width':w,'height':900},reduced_motion='reduce')
  page.goto('http://127.0.0.1:5080/admin/login');page.locator('[name=username]').fill('synthetic');page.locator('[name=password]').fill('local-only-browser-test');page.get_by_role('button',name='Accedi',exact=True).click()
  page.goto('http://127.0.0.1:5080/admin/recuperi');assert page.locator('[name=registration_id]').count()==1;page.locator('[name=registration_id]').check();page.screenshot(path=f'/tmp/admin-phase6-browser/recovery-populated-{w}.png')
  for route,name in [('/iscrizione-corsi/accompagnamento-nascita','open-day-public'),('/open-day/cancel/synthetic-open-day-cancel','cancel'),('/recupero-corso/synthetic-recovery-browser','private-recovery')]:
   page.goto('http://127.0.0.1:5080'+route);page.locator('h1').scroll_into_view_if_needed();assert page.evaluate('document.documentElement.scrollWidth <= innerWidth');page.screenshot(path=f'/tmp/admin-phase6-browser/{name}-{w}.png',full_page=True)
  page.close()
 b.close()
