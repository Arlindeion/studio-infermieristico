const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
test('receipt popup opens and closes its own native dialog', () => {
    const listeners = {};
    vm.runInNewContext(fs.readFileSync('static/js/admin-azioni.js', 'utf8'), {
        document: {addEventListener: (name, handler) => {listeners[name] = handler;}}
    });
    let opened = 0, closed = 0;
    const dialog = {showModal: () => opened++, close: () => closed++};
    const opener = {closest: () => ({querySelector: () => dialog})};
    const closer = {closest: () => dialog};
    listeners.click({target: {closest: selector => selector === '[data-receipt-open]' ? opener : null}});
    assert.equal(opened, 1);
    listeners.click({target: {closest: selector => selector === '[data-receipt-close]' ? closer : null}});
    assert.equal(closed, 1);
});
