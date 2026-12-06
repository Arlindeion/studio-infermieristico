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
