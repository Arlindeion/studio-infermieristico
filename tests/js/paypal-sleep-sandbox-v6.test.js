const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const script = fs.readFileSync(path.resolve(__dirname, '../../static/js/paypal-sleep-sandbox-v6.js'), 'utf8');

async function setup(eligible = true) {
    let callbacks, click, startArgs;
    const requests = [];
    const status = {textContent: ''};
    const button = {hidden: true, removeAttribute() { this.hidden = false; },
        addEventListener(event, handler) { click = handler; }};
    const sdk = {
        findEligibleMethods: async () => ({isEligible: () => eligible,
            getDetails: () => ({productCode: 'PAY_IN_3', countryCode: 'IT'})}),
        createPayLaterOneTimePaymentSession(options) {
            callbacks = options;
            return {start: async (options, order) => { startArgs = [options, await order]; }};
        }
    };
    await vm.runInNewContext(script, {
        document: {getElementById: id => id === 'paypal-sandbox-status' ? status : {
            dataset: {clientId: 'synthetic-client', amount: '200.00', createUrl: '/order', csrfToken: 'test-csrf'},
            querySelector: () => button
        }},
        window: {paypal: {createInstance: async () => sdk}},
        fetch: async (url, options) => { requests.push({url, options});
            return {ok: true, json: async () => ({orderId: 'TESTORDER123456789'})}; }
    });
    return {button, status, requests, get callbacks() { return callbacks; },
        get startArgs() { return startArgs; }, click: () => click()};
}

test('v6 opens a dedicated Pay Later session only on click', async () => {
    const view = await setup();
    assert.equal(view.requests.length, 0);
    assert.equal(view.button.productCode, 'PAY_IN_3');
    await view.click();
    assert.equal(view.startArgs[0].presentationMode, 'popup');
    assert.equal(view.startArgs[1].orderId, 'TESTORDER123456789');
    assert.equal(view.requests[0].options.headers['X-CSRF-Token'], 'test-csrf');
});

test('v6 approval never captures or confirms payment', async () => {
    const view = await setup();
    await view.click();
    view.callbacks.onApprove({orderId: 'TESTORDER123456789'});
    assert.equal(view.requests.length, 1);
    assert.match(view.status.textContent, /prima dell’incasso/);
});

test('v6 ineligible buyer has no fallback or order creation', async () => {
    const view = await setup(false);
    assert.equal(view.button.hidden, true);
    assert.equal(view.callbacks, undefined);
    assert.equal(view.requests.length, 0);
});
