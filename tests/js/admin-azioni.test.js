const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const script = fs.readFileSync(
    path.resolve(__dirname, '../../static/js/admin-azioni.js'),
    'utf8'
);

test('il codice fiscale è disponibile solo per una nuova persona e non passa tra persone diverse', () => {
    const listeners = {};
    const personSelect = {
        value: '',
        selectedOptions: [{dataset: {nome: 'Persona Test', telefono: '3330000000', email: 'test@example.invalid'}}],
        addEventListener: (event, handler) => { listeners[event] = handler; },
    };
    const taxCodeField = {hidden: false};
    const elements = Object.fromEntries(
        ['nome', 'telefono', 'email', 'codice_fiscale', 'confirm_missing_contacts']
            .map(name => [name, {value: '', disabled: false}])
    );
    const message = {textContent: '', hidden: true};
    const form = {
        elements,
        addEventListener() {},
        querySelector: selector => ({
            '[data-new-person-tax-code]': taxCodeField,
            '.admin-inline-form-message': message,
        })[selector] || null,
    };
    const document = {
        addEventListener: (event, handler) => { if (event === 'DOMContentLoaded') handler(); },
        querySelector: () => null,
        querySelectorAll: () => [],
        getElementById: id => ({
            'admin-new-appointment-form': form,
            'admin-appointment-person': personSelect,
        })[id] || null,
    };
    vm.runInNewContext(script, {document});
    assert.equal(taxCodeField.hidden, false);
    assert.equal(elements.codice_fiscale.disabled, false);
    elements.codice_fiscale.value = 'TSTPRS80A01G482X';
    personSelect.value = '1';
    listeners.change.call(personSelect);
    assert.equal(taxCodeField.hidden, true);
    assert.equal(elements.codice_fiscale.disabled, true);
    assert.equal(elements.codice_fiscale.value, '');
    assert.equal(elements.nome.value, 'Persona Test');
    assert.equal(elements.telefono.value, '3330000000');
    assert.equal(elements.email.value, 'test@example.invalid');
    elements.confirm_missing_contacts.value = '1';
    personSelect.value = '';
    listeners.change.call(personSelect);
    assert.equal(elements.nome.value, '');
    assert.equal(elements.telefono.value, '');
    assert.equal(elements.email.value, '');
    assert.equal(elements.confirm_missing_contacts.value, '0');
    assert.equal(taxCodeField.hidden, false);
    assert.equal(elements.codice_fiscale.disabled, false);
    assert.equal(elements.codice_fiscale.value, '');
});

test('apre il modal Calendar soltanto quando il server lo richiede', () => {
    assert.match(script, /\[data-calendar-conflict-modal\]\[data-open-on-load\]/);
    assert.match(script, /typeof modalConflittiCalendar\.showModal === 'function'/);
    assert.match(script, /modalConflittiCalendar\.showModal\(\)/);
});

test('registra una sola volta i collegamenti rapidi tra sezioni admin', () => {
    const registrazioni = script.match(/querySelectorAll\('\[data-admin-jump\]'\)/g) || [];
    const funzioneCambioPannello = script.match(/function mostraPannelloAdmin[\s\S]*?\n    \}\n\n    if/);

    assert.equal(registrazioni.length, 1);
    assert.ok(funzioneCambioPannello);
    assert.doesNotMatch(funzioneCambioPannello[0], /data-admin-jump|addEventListener/);
});

test('mantiene tutti i collegamenti admin e gli alias storici', () => {
    const names = ['agenda', 'richieste', 'corsi', 'nuovo-corso', 'aziende', 'pazienti',
        'attivita', 'errori', 'impostazioni', 'eventi', 'prenotazioni', 'archivio-corsi', 'call-sonno'];
    const cases = names.map(name => [`#admin-${name}`, name]);
    cases.push(['#admin-persone', 'pazienti'], ['#admin-percorsi-accompagnamento', 'corsi']);
    for (const [hash, expectedPanel] of cases) {
        const panels = names.map(name => ({
            dataset: {adminPanel: name},
            classList: {toggle(className, hidden) {this.hidden = hidden;}},
        }));
        const buttons = names.map(name => ({
            dataset: {adminTarget: name},
            classList: {toggle() {}},
            setAttribute() {}, removeAttribute() {},
            addEventListener(event, callback) {this.click = callback;},
        }));
        let currentHash = hash;
        const document = {
            addEventListener(event, callback) {if (event === 'DOMContentLoaded') callback();},
            querySelector() {return null;},
            getElementById() {return null;},
            querySelectorAll(selector) {
                if (selector === '[data-admin-target]') return buttons;
                if (selector === '[data-admin-panel]') return panels;
                return [];
            },
        };
        const window = {
            addEventListener() {},
            location: {hash, search: ''},
            history: {replaceState(state, title, nextHash) {currentHash = nextHash;}},
        };
        vm.runInNewContext(script, {document, window, URLSearchParams});
        assert.deepEqual(panels.filter(panel => !panel.classList.hidden).map(panel => panel.dataset.adminPanel), [expectedPanel]);
        for (const button of buttons) {
            button.click();
            assert.equal(currentHash, `#admin-${button.dataset.adminTarget}`);
            assert.deepEqual(panels.filter(panel => !panel.classList.hidden).map(panel => panel.dataset.adminPanel), [button.dataset.adminTarget]);
        }
    }
});

test('limita il flusso open day al corso di accompagnamento alla nascita', () => {
    assert.match(script, /dataset\.corsoTipo === 'accompagnamento-nascita'/);
    assert.match(script, /opzioneOpenDayManuale\.disabled = !openDayDisponibile/);
    assert.match(script, /tipoRichiestaManuale\.value = 'richiesta_iscrizione'/);
});

test('apre fuori dal calendario i dettagli dopo un secondo continuato', () => {
    assert.match(script, /const HOVER_DELAY_MS = 1000;/);
    assert.match(script, /document\.body\.appendChild\(anteprima\)/);
    assert.match(script, /setTimeout\(\(\) => apriAnteprima\(evento\), HOVER_DELAY_MS\)/);
    assert.match(script, /addEventListener\('pointerenter'/);
    assert.match(script, /addEventListener\('pointerleave'/);
});

test('rende l’anteprima mensile utilizzabile anche da tastiera', () => {
    assert.match(script, /addEventListener\('focus', \(\) => apriAnteprima\(evento\)\)/);
    assert.match(script, /event\.key === 'Escape'/);
    assert.match(script, /setAttribute\('aria-describedby', anteprima\.id\)/);
});

test('conferma i contatti mancanti senza svuotare il modulo', () => {
    assert.match(script, /document\.getElementById\('admin-new-appointment-form'\)/);
    assert.match(script, /Mancano \$\{mancanti\.join\(' e '\)\}/);
    assert.match(script, /window\.confirm/);
    assert.match(script, /confirm_missing_contacts/);
    assert.match(script, /new FormData\(nuovoAppuntamentoForm\)/);
    assert.match(script, /i dati sono ancora nel modulo/);
    assert.doesNotMatch(script, /nuovoAppuntamentoForm\.reset\(/);
});

test('apre il calendario e usa menu distinti per ore e minuti', () => {
    assert.match(script, /document\.getElementById\('admin-appointment-date'\)/);
    assert.match(script, /typeof dataAppuntamento\.showPicker === 'function'/);
    assert.match(script, /dataAppuntamento\.showPicker\(\)/);
});

test('invia subito il mese selezionato senza pulsante aggiuntivo', () => {
    assert.match(script, /querySelector\('\[data-submit-on-change\]'\)/);
    assert.match(script, /addEventListener\('change'/);
    assert.match(script, /this\.form\.requestSubmit\(\)/);
});

test('mostra nello stesso modulo gli errori restituiti dal server', () => {
    assert.match(script, /mostraErroreModulo\(risultato\.message/);
    assert.match(script, /X-Requested-With': 'XMLHttpRequest'/);
});
