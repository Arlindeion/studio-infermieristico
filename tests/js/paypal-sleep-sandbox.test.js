const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const script = fs.readFileSync(path.resolve(__dirname, '../../static/js/paypal-sleep-sandbox.js'), 'utf8');

function setup(eligible = true, api = true) {
    let config;
    let renders = 0;
    let reloads = 0;
    const status = {textContent: ''};
    const requests = [];
    const context = {
        document: {getElementById: (id) => id === 'paypal-paylater-container' ? {
            dataset: {createUrl: '/order', captureUrl: '/capture', csrfToken: 'synthetic-csrf'}
        } : id === 'paypal-sandbox-status' ? status : null},
        window: {
            location: {reload: () => { reloads++; }},
            paypal: api ? {FUNDING: {PAYLATER: 'paylater'}, Buttons: (options) => {
                config = options;
                return {isEligible: () => eligible, render: async () => { renders++; }};
            }} : undefined
        },
        fetch: async (url, options) => {
            requests.push({url, options});
            return {ok: true, json: async () => url === '/order' ? {orderId: 'TESTORDER123456789'} : {status:'confirmed', installments_verified:false}};
        }
    };
    vm.runInNewContext(script, context);
    return {get config() { return config; }, status, requests,
        get renders() { return renders; }, get reloads() { return reloads; }};
}

test('mostra soltanto Pay Later e non avvia ordini prima del clic', () => {
    const view = setup();
    assert.equal(view.config.fundingSource, 'paylater');
    assert.equal(view.renders, 1);
    assert.equal(view.requests.length, 0);
});

test('non offre PayPal ordinario quando le rate non sono idonee', () => {
    const view = setup(false);
    assert.equal(view.renders, 0);
    assert.match(view.status.textContent, /non è disponibile/);
});

test('crea e verifica sul server con CSRF, senza dichiarare le tre rate approvate', async () => {
    const view = setup();
    const id = await view.config.createOrder();
    assert.equal(id, 'TESTORDER123456789');
    await view.config.onApprove({orderID: id});
    assert.equal(view.requests[1].options.headers['X-CSRF-Token'], 'synthetic-csrf');
    assert.equal(view.requests[1].url, '/capture');
    assert.equal(view.reloads, 1);
});

test('annullamento e SDK assente non confermano il pagamento', () => {
    const view = setup();
    view.config.onCancel();
    assert.equal(view.requests.length, 0);
    assert.match(view.status.textContent, /non è confermato/);
    assert.match(setup(true, false).status.textContent, /non è disponibile/);
});
