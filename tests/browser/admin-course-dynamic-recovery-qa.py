"""Synthetic recovery branches, focus and persisted admin afterstates on loopback5080."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
output = Path('/tmp/admin-phase6-fix1-browser')
output.mkdir(exist_ok=True)
results=[]
with sync_playwright() as playwright:
    browser=playwright.chromium.launch(executable_path='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless=True)
    for width in [1440,390]:
        page=browser.new_page(viewport={'width':width,'height':900},reduced_motion='reduce')
        for kind, token in [('weaning','synthetic-weaning-recovery'),('blsd','synthetic-blsd-recovery')]:
            page.goto('http://127.0.0.1:5080/recupero-corso/'+token)
            if kind=='weaning':
                assert page.get_by_role('group',name='Bambino 1: informazioni attuali').count()==1
                assert page.get_by_role('group',name='Bambino 2: informazioni attuali').count()==1
                for prefix in ['', 'child_2_']:
                    page.locator(f'[name={prefix}age_months]').fill('8')
                    page.locator(f'[name={prefix}weaning_started]').select_option('Sì')
                    page.locator(f'[name={prefix}weaning_method]').select_option('Altro')
                    page.locator(f'[name={prefix}other_method]').fill('Metodo sintetico')
                    page.locator(f'[name={prefix}known_allergies]').select_option('Sì')
                    page.locator(f'[name={prefix}allergy_foods]').fill('Allergene sintetico')
                page.locator('[name=child_2_known_allergies]').select_option('No')
                page.locator('[name=child_2_allergy_foods]').fill('')
                page.locator('[name=allergy_consent]').check()
                page.locator('[name=weaning_declaration]').check()
                focus=page.locator('[name=child_2_age_months]')
            else:
                group=page.get_by_role('group',name='Dati attuali del partecipante BLS-D')
                assert group.locator('input').count()>4
                for control in group.locator('input').all():
                    control.fill('Dato sintetico aggiornato')
                    assert control.evaluate('(el)=>el.labels.length')>0
                focus=group.locator('input').first
            # Verify programmatic label association, touch-size text controls and keyboard focus.
            for control in page.locator('input:not([type=hidden]):not([type=checkbox]), select, textarea').all():
                assert control.evaluate('(el)=>el.labels.length')>0
                assert control.bounding_box()['height']>=40
            focus.focus();assert focus.evaluate('(el)=>el===document.activeElement')
            page.keyboard.press('Tab');assert not focus.evaluate('(el)=>el===document.activeElement')
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.screenshot(path=str(output/f'{kind}-{width}.png'),full_page=True)
            results.append({'width':width,'branch':kind,'labels':True,'keyboard':True,'touchControls':True,'overflow':False})
        page.goto('http://127.0.0.1:5080/admin/login')
        page.locator('[name=username]').fill('synthetic');page.locator('[name=password]').fill('local-only-browser-test');page.get_by_role('button',name='Accedi',exact=True).click()
        page.goto('http://127.0.0.1:5080/admin/pratica/IscrizioneCorso/1')
        page.locator('[data-receipt-open]').first.click()
        page.locator('dialog[open] [name=method]').select_option('POS')
        page.locator('dialog[open] button[value=settle]').click()
        history=page.locator('section').filter(has=page.get_by_text('Storico incassi e assenze',exact=True))
        operation=history.locator('details').last
        operation.locator('summary').click();operation.locator('[name=reason]').fill('Correzione sintetica QA dinamica')
        operation.get_by_role('button',name='Registra correzione').click()
        history=page.locator('section').filter(has=page.get_by_text('Storico incassi e assenze',exact=True))
        expect(history).to_contain_text('Correzione sintetica QA dinamica')
        expect(history).to_contain_text('Saldato')
        expect(history).to_contain_text('Correzione')
        history.scroll_into_view_if_needed();page.screenshot(path=str(output/f'receipt-afterstate-{width}.png'))
        page.goto('http://127.0.0.1:5080/admin?course_section=open-days')
        form=page.locator('form[action*="/esito"]').first
        form.locator('[name=outcome]').select_option('iscritta');form.locator('[name=series_id]').select_option('1')
        form.locator('[value=calendar]' if width==1440 else '[value=associate]').click()
        page.goto('http://127.0.0.1:5080/admin?course_section=birth-series')
        recipients=page.locator('[name=reminder_emails]').first
        expect(recipients).to_contain_text('test@example.invalid')
        assert page.locator('.birth-meeting-list > li').count()==10
        recipients.scroll_into_view_if_needed();page.screenshot(path=str(output/f'recipients-afterstate-{width}.png'))
        results.append({'width':width,'receiptHistoryVerified':True,'associatedRecipientVerified':True,'meetings':10})
        page.close()
    browser.close()
(output/'results.json').write_text(json.dumps(results,indent=2))
print(json.dumps(results))
