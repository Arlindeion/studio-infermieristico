const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const script = fs.readFileSync(
    path.resolve(__dirname, '../../static/js/course-registration.js'),
    'utf8'
);

test('aggiorna il luogo fisso quando cambia la data del corso', () => {
    assert.match(script, /\[data-course-date-select\]/);
    assert.match(script, /\[data-course-location-output\]/);
    assert.match(script, /selectedOptions\[0\]/);
    assert.match(script, /dataset\.courseLocation/);
    assert.match(script, /dateSelect\.addEventListener\('change', updateCourseLocation\)/);
});

test('non genera errori nelle pagine prive dei campi corso', () => {
    assert.match(script, /if \(dateSelect && locationOutput\)/);
    assert.match(script, /if \(!courseForm\) return;/);
});

test('mostra i dati del secondo partecipante soltanto per la coppia', () => {
    assert.match(script, /\[data-second-participant-fields\]/);
    assert.match(script, /startsWith\('coppia'\)/);
    assert.match(script, /secondParticipantFields\.hidden = !isCouple/);
    assert.match(script, /secondParticipantName\.required = isCouple/);
    assert.match(script, /secondParticipantTaxCode\.disabled = !isCouple/);
});

test('riporta gli errori al campo da correggere senza tornare in cima', () => {
    assert.match(script, /\[data-course-form-error\]/);
    assert.match(script, /dataset\.errorField/);
    assert.match(script, /scrollIntoView\(\{block: 'center'/);
    assert.match(script, /setAttribute\('aria-invalid', 'true'\)/);
    assert.match(script, /field-error-message/);
    assert.match(script, /field\.validationMessage/);
    assert.match(script, /focus\(\{preventScroll: true\}\)/);
});

test('il pulsante usa i posti richiesti e la disponibilità della data scelta', () => {
    const editions = fs.readFileSync(path.resolve(__dirname, '../../static/js/course-editions.js'), 'utf8');
    const date = {value: '', selectedOptions: [{dataset: {seatLimit: '1', payable: '1'}}]};
    const count = {value: '1'};
    let update;
    const form = {
        elements: {data_corso: date, adult_count: count},
        addEventListener(event, handler) { if (event === 'change') update = handler; },
    };
    const button = {form, dataset: {courseSubmit: 'bls-d'}};
    const document = {
        querySelector: () => null,
        querySelectorAll: selector => selector === '[data-course-submit]' ? [button] : [],
    };
    require('node:vm').runInNewContext(editions, {document});
    assert.equal(button.disabled, true);
    date.value = '1';
    update();
    assert.equal(button.textContent, 'Prosegui al pagamento Nexi');
    date.selectedOptions[0].dataset.payable = '0';
    update();
    assert.equal(button.disabled, true);
    count.value = '2';
    update();
    assert.equal(button.disabled, false);
    assert.equal(button.textContent, 'Richiedi un posto in lista d’attesa');
});

test('una seconda email errata non blocca il passaggio da coppia a singolo', () => {
    const group = {classList: {remove() {}}, querySelector() {return null;}};
    function field() {return {disabled: false, value: '', closest() {return group;}, removeAttribute() {}};}
    const fields = {nome_secondo_partecipante: field(), codice_fiscale_secondo_partecipante: field(), second_email: field()};
    const panel = {hidden: false, querySelector(selector) {return fields[selector.match(/name="([^"]+)"/)[1]];}};
    let update;
    const participation = {value: 'Singolo 34 euro', addEventListener(event, callback) {update = callback;}};
    const document = {
        addEventListener(event, callback) {callback();},
        querySelector(selector) {return selector === '[data-second-participant-fields]' ? panel : null;},
        getElementById(id) {return id === 'partecipazione' ? participation : null;},
    };
    require('node:vm').runInNewContext(script, {document});
    assert.equal(fields.second_email.disabled, true);
    participation.value = 'Coppia 60 euro'; update();
    fields.second_email.value = 'abc';
    assert.equal(fields.second_email.disabled, false);
    participation.value = 'Singolo 34 euro'; update();
    assert.equal(panel.hidden, true);
    assert.equal(fields.second_email.disabled, true);
    participation.value = 'Coppia 60 euro'; update();
    assert.equal(fields.second_email.disabled, false);
    assert.equal(fields.second_email.value, 'abc');
});

test('due bambini richiedono due posti anche con un adulto e senza addebiti in lista attesa', () => {
    const editions = fs.readFileSync(path.resolve(__dirname, '../../static/js/course-editions.js'), 'utf8');
    const date = {value: '1', selectedOptions: [{dataset: {weaning: '1', seatLimit: '1', payable: '1'}}]};
    const children = {value: '2'};
    let update;
    const form = {
        elements: {data_corso: date, weaning_children: children},
        addEventListener(event, callback) {update = callback;},
    };
    const button = {form, dataset: {courseSubmit: 'laboratorio-infanzia'}};
    const document = {
        querySelector() {return null;},
        querySelectorAll(selector) {return selector === '[data-course-submit]' ? [button] : [];},
    };
    require('node:vm').runInNewContext(editions, {document});
    assert.equal(button.textContent, 'Richiedi un posto in lista d’attesa');
    children.value = '1'; update();
    assert.equal(button.textContent, 'Prosegui al pagamento Nexi');
    children.value = '2'; date.selectedOptions[0].dataset.seatLimit = '2'; update();
    assert.equal(button.textContent, 'Prosegui al pagamento Nexi');
    date.selectedOptions[0].dataset.payable = '0'; update();
    assert.equal(button.disabled, true);
});
