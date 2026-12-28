const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');

const source = fs.readFileSync('static/js/sleep-diary.js', 'utf8');

function setup({draft, responses = []} = {}) {
    const windowListeners = {};
    const formListeners = {};
    const status = {textContent: '', setAttribute() {}};
    const controls = {
        nap_completeness: [{name: 'nap_completeness', type: 'select-one', value: ''}],
        special_events: [{name: 'special_events', type: 'checkbox', value: 'travel', checked: true}],
    };
    const makeRow = () => {
        const field = {name: 'nap_start', type: 'time', value: ''};
        const legend = {textContent: ''};
        return {
            field, legend,
            querySelector: (selector) => selector === 'legend' ? legend : field,
            querySelectorAll: (selector) => selector === '[name]' ? [field] : [],
            remove() { list.children.splice(list.children.indexOf(this), 1); },
        };
    };
    const list = {
        children: [makeRow(), makeRow(), makeRow()],
        append(fragment) { this.children.push(fragment.row); },
        replaceChildren() { this.children = []; },
        querySelectorAll: (selector) => selector.includes('legend') ? list.children.map((row) => row.legend) : list.children,
        closest: () => form,
        addEventListener() {},
    };
    const template = {content: {
        querySelectorAll: () => [{name: 'nap_start'}],
        cloneNode: () => {
            const row = makeRow();
            return {row, querySelector: () => row};
        },
    }};
    let clickCount = 0;
    const button = {addEventListener() {}, click() { if (++clickCount > 30) throw Error('unbounded click loop'); }};
    const form = {
        dataset: {autosaveUrl: '/draft'},
        querySelector(selector) {
            return {'[data-sleep-save-status]': status, '[data-nap-list]': list, '[data-nap-template]': template, '[data-add-nap]': button}[selector] || null;
        },
        querySelectorAll(selector) {
            if (selector === 'input[type="checkbox"]') return controls.special_events;
            if (selector === '[name]') return Object.values(controls).flat();
            const name = selector.match(/\[name="(.*?)"\]/)?.[1];
            return name === 'nap_start' ? list.children.map((row) => row.field) : controls[name] || [];
        },
        addEventListener(name, fn) { formListeners[name] = fn; },
    };
    const timers = new Map(); let timerId = 0; let requests = 0;
    const navigator = {onLine: true};
    vm.runInNewContext(source, {
        document: {
            addEventListener: (_name, listener) => listener(),
            querySelector: (selector) => selector === '.sleep-family-form' ? form : null,
            querySelectorAll: (selector) => selector === '[data-nap-list]' ? [list] : [],
            getElementById: (id) => id === 'sleep-resumable-draft' && draft ? {textContent: JSON.stringify(draft)} : null,
        },
        window: {addEventListener(name, fn) { windowListeners[name] = fn; }},
        navigator, CSS: {escape: (value) => value},
        FormData: class {},
        fetch: async () => { requests++; const response = responses.shift(); if (response instanceof Error) throw response; return response || {ok: true}; },
        setTimeout: (fn, delay) => { const id = ++timerId; timers.set(id, {fn, delay}); return id; },
        clearTimeout: (id) => timers.delete(id),
    });
    const runTimer = async () => { const [id, timer] = timers.entries().next().value; timers.delete(id); await timer.fn(); };
    return {list, status, controls, formListeners, windowListeners, navigator, timers, runTimer, get requests() { return requests; }, get clickCount() {return clickCount;}};
}

test('una bozza ripristina esattamente i riposini, non i campi scalari, e deseleziona checkbox assenti', () => {
    const page = setup({draft: {nap_start: ['10:00', '14:00'], nap_completeness: ['complete']}});
    assert.deepEqual(page.list.children.map((row) => row.field.value), ['10:00', '14:00']);
    assert.equal(page.controls.nap_completeness[0].value, 'complete');
    assert.equal(page.controls.special_events[0].checked, false);
    assert.equal(page.clickCount, 0);
});

test('una bozza priva di righe di riposino non conserva righe salvate da un altro caregiver', () => {
    const page = setup({draft: {nap_completeness: ['none']}});
    assert.equal(page.list.children.length, 0);
});

test('il salvataggio automatico ritenta dopo un errore di rete', async () => {
    const page = setup({responses: [new Error('rete assente'), {ok: true}]});
    page.formListeners.input();
    await page.runTimer();
    assert.equal(page.requests, 1);
    assert.equal(page.timers.size, 1);
    await page.runTimer();
    assert.equal(page.requests, 2);
    assert.match(page.status.textContent, /Bozza salvata automaticamente/);
});

test('il salvataggio automatico riparte quando torna la connessione', async () => {
    const page = setup();
    page.navigator.onLine = false;
    page.formListeners.input();
    await page.runTimer();
    assert.equal(page.requests, 0);
    page.navigator.onLine = true;
    page.windowListeners.online();
    assert.equal(page.timers.size, 1);
    await page.runTimer();
    assert.equal(page.requests, 1);
});
