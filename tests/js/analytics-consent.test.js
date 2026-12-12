const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const consentScript = fs.readFileSync(
    path.resolve(__dirname, '../../static/js/analytics-consent.js'),
    'utf8'
);
const conversionScript = fs.readFileSync(
    path.resolve(__dirname, '../../static/js/conversion-tracking.js'),
    'utf8'
);

class FakeEventTarget {
    constructor() {
        this.listeners = new Map();
    }

    addEventListener(type, listener) {
        const listeners = this.listeners.get(type) || [];
        listeners.push(listener);
        this.listeners.set(type, listeners);
    }

    dispatch(type, event = {}) {
        (this.listeners.get(type) || []).forEach((listener) => listener(event));
    }
}

class FakeElement extends FakeEventTarget {
    constructor(document, tagName = 'div') {
        super();
        this.document = document;
        this.tagName = tagName.toUpperCase();
        this.attributes = new Map();
        this.dataset = {};
        this.className = '';
        this.content = '';
        this.innerHTML = '';
        this.async = false;
        this.src = '';
    }

    setAttribute(name, value) {
        this.attributes.set(name, String(value));
    }

    remove() {
        if (this.document.banner === this) {
            this.document.banner = null;
        }
    }
}

class FakeDocument extends FakeEventTarget {
    constructor(options = {}) {
        super();
        this.meta = new FakeElement(this, 'meta');
        this.meta.content = options.measurementId || 'G-TEST123';
        this.pagePath = options.privatePage ? null : { content: '/consulenze-online' };
        this.pageUrl = { content: 'https://scstudioinfermieristico.it/consulenze-online' };
        this.pageTitle = { content: 'Consulenza del sonno infantile' };
        this.referrer = options.referrer || '';
        this.preferences = new FakeElement(this, 'button');
        this.banner = null;
        this.scripts = [];
        this.cookieValue = options.cookies || '';
        this.cookieWrites = [];
        this.head = {
            appendChild: (element) => {
                this.scripts.push(element);
            }
        };
        this.body = {
            appendChild: (element) => {
                if (element.className === 'cookie-banner') {
                    this.banner = element;
                }
            }
        };
    }

    querySelector(selector) {
        if (selector === 'meta[name="google-analytics-id"]') {
            return this.meta;
        }
        if (selector === 'meta[name="analytics-page-path"]') return this.pagePath;
        if (selector === 'meta[name="analytics-page-url"]') return this.pageUrl;
        if (selector === 'meta[name="analytics-page-title"]') return this.pageTitle;
        if (selector === '.cookie-banner') {
            return this.banner;
        }
        return null;
    }

    getElementById(id) {
        return id === 'cookie-preferences' ? this.preferences : null;
    }

    createElement(tagName) {
        return new FakeElement(this, tagName);
    }

    get cookie() {
        return this.cookieValue;
    }

    set cookie(value) {
        this.cookieWrites.push(value);
    }
}

function createConsentEnvironment(options = {}) {
    const document = new FakeDocument(options);
    const values = new Map();
    if (options.savedChoice) {
        values.set('sc_analytics_consent', options.savedChoice);
        if (!options.legacyChoice) values.set('sc_analytics_consent_record', JSON.stringify({choice:options.savedChoice,version:options.consentVersion || '2026-12-12',at:Date.now()-(options.ageDays || 0)*86400000}));
    }
    const localStorage = {
        getItem(key) {
            return values.has(key) ? values.get(key) : null;
        },
        setItem(key, value) {
            values.set(key, String(value));
        }
    };
    const window = { location: { pathname: options.pathname || '/consulenze-online' } };
    const context = {
        Date,
        URL,
        document,
        encodeURIComponent,
        localStorage,
        window
    };
    window.window = window;
    window.document = document;
    window.localStorage = localStorage;
    vm.runInNewContext(consentScript, context);
    document.dispatch('DOMContentLoaded');
    return { document, localStorage, values, window };
}

function clickCookieChoice(environment, choice) {
    const choiceButton = {
        dataset: { cookieChoice: choice }
    };
    environment.document.banner.dispatch('click', {
        target: {
            closest(selector) {
                return selector === '[data-cookie-choice]' ? choiceButton : null;
            }
        }
    });
}

function gtagCalls(window) {
    return (window.dataLayer || []).map((entry) => Array.from(entry));
}

test('non carica Google Analytics prima di una scelta', () => {
    const environment = createConsentEnvironment();

    assert.ok(environment.document.banner);
    assert.equal(environment.document.scripts.length, 0);
    assert.equal(environment.window.gtag, undefined);
});

test('accettare carica GA e aggiorna il consenso prima della configurazione', () => {
    const environment = createConsentEnvironment();

    clickCookieChoice(environment, 'accepted');

    assert.equal(environment.values.get('sc_analytics_consent'), 'accepted');
    assert.equal(environment.document.banner, null);
    assert.equal(environment.document.scripts.length, 1);
    assert.equal(
        environment.document.scripts[0].src,
        'https://www.googletagmanager.com/gtag/js?id=G-TEST123'
    );
    const calls = gtagCalls(environment.window);
    assert.deepEqual(calls[0].slice(0, 2), ['consent', 'default']);
    assert.equal(calls[0][2].analytics_storage, 'denied');
    assert.deepEqual(calls[1].slice(0, 2), ['consent', 'update']);
    assert.equal(calls[1][2].analytics_storage, 'granted');
    assert.deepEqual(calls[3].slice(0, 2), ['config', 'G-TEST123']);
});

test('una scelta rifiutata persistente non carica GA né riapre il banner', () => {
    const environment = createConsentEnvironment({ savedChoice: 'rejected' });

    assert.equal(environment.document.banner, null);
    assert.equal(environment.document.scripts.length, 0);
    assert.equal(environment.window.gtag, undefined);
});

test('una scelta non riconosciuta riapre il banner senza caricare GA', () => {
    const environment = createConsentEnvironment({ savedChoice: 'valore-obsoleto' });

    assert.ok(environment.document.banner);
    assert.equal(environment.document.scripts.length, 0);
});

test('revocare aggiorna il consenso e rimuove i cookie Analytics', () => {
    const environment = createConsentEnvironment({
        savedChoice: 'accepted',
        cookies: '_ga=abc; _ga_TEST=def; _gid=ghi; session=tecnica'
    });

    environment.document.preferences.dispatch('click');
    assert.ok(environment.document.banner);
    clickCookieChoice(environment, 'rejected');

    assert.equal(environment.values.get('sc_analytics_consent'), 'rejected');
    const calls = gtagCalls(environment.window);
    const lastConsentCall = calls.filter(
        (call) => call[0] === 'consent' && call[1] === 'update'
    ).at(-1);
    assert.equal(lastConsentCall[2].analytics_storage, 'denied');
    assert.ok(environment.document.cookieWrites.some((value) => value.startsWith('_ga=')));
    assert.ok(environment.document.cookieWrites.some((value) => value.startsWith('_ga_TEST=')));
    assert.ok(environment.document.cookieWrites.some((value) => value.startsWith('_gid=')));
    assert.ok(!environment.document.cookieWrites.some((value) => value.startsWith('session=')));
});

function runConversionTracking(savedChoice, options = {}) {
    const document = new FakeDocument(options);
    const calls = [];
    const window = {
        location: { pathname: options.pathname || '/consulenze-online' },
        gtag(...args) {
            calls.push(args);
        }
    };
    const localStorage = {
        getItem() {
            return savedChoice;
        }
    };
    vm.runInNewContext(conversionScript, {
        document,
        localStorage,
        window
    });
    document.dispatch('click', {
        target: {
            closest(selector) {
                if (selector !== '[data-conversion]') {
                    return null;
                }
                return {
                    dataset: { conversion: 'sleep_booking' },
                    href: options.href || 'https://example.test/prenota-call-sonno'
                };
            }
        }
    });
    return calls;
}

test('il tracciamento conversioni parte soltanto con consenso accettato', () => {
    assert.equal(runConversionTracking(null).length, 0);
    assert.equal(runConversionTracking('rejected').length, 0);

    const acceptedCalls = runConversionTracking('accepted');
    assert.equal(acceptedCalls.length, 1);
    assert.equal(acceptedCalls[0][0], 'event');
    assert.equal(acceptedCalls[0][1], 'conversion_click');
    assert.equal(acceptedCalls[0][2].conversion_name, 'sleep_booking');
});


test('una pagina privata non carica GA anche con consenso salvato', () => {
    const env = createConsentEnvironment({savedChoice:'accepted', privatePage:true});
    assert.equal(env.document.scripts.length, 0);
    assert.equal(env.window.gtag, undefined);
});

test('GA riceve URL pubblico pulito e referrer limitato alla sola origine', () => {
    const env = createConsentEnvironment({savedChoice:'accepted', referrer:'https://example.test/offerta/token-sintetico?email=test@example.invalid'});
    const config = gtagCalls(env.window).find(c => c[0] === 'config')[2];
    assert.equal(config.page_location, 'https://scstudioinfermieristico.it/consulenze-online');
    assert.equal(config.page_referrer, 'https://example.test/');
    assert.equal(config.page_title, 'Consulenza del sonno infantile');
    assert.equal(config.allow_google_signals, false);
    assert.equal(config.allow_ad_personalization_signals, false);
    assert.equal(config.cookie_domain, 'none');
});

test('revoca disabilita la raccolta per la proprietà già caricata', () => {
    const env = createConsentEnvironment({savedChoice:'accepted'});
    env.document.preferences.dispatch('click');
    clickCookieChoice(env, 'rejected');
    assert.equal(env.window['ga-disable-G-TEST123'], true);
});

test('clic con token privati non trasmettono il collegamento', () => {
    const calls = runConversionTracking('accepted', {href:'https://example.test/offerta-sonno/token-sintetico?email=test@example.invalid'});
    assert.equal(calls.length, 1);
    assert.ok(!JSON.stringify(calls).includes('token-sintetico'));
    assert.ok(!JSON.stringify(calls).includes('example.invalid'));
    assert.equal(calls[0][2].page_path, '/consulenze-online');
});

test('clic da pagine private sono esclusi anche se gtag è presente', () => {
    assert.equal(runConversionTracking('accepted', {privatePage:true, pathname:'/offerta-sonno/token-sintetico'}).length, 0);
});


test('una scelta scaduta o precedente richiede un nuovo consenso senza caricare GA', () => {
    for (const options of [{ageDays:190},{legacyChoice:true},{consentVersion:'2026-01-01'}]) {
        const env = createConsentEnvironment({savedChoice:'accepted',...options});
        assert.equal(env.document.scripts.length,0);
        assert.ok(env.document.banner);
    }
});

test('preferenze nella privacy non caricano GA senza una pagina pubblica misurabile', () => {
    const env = createConsentEnvironment({privatePage:true});
    clickCookieChoice(env,'accepted');
    assert.equal(env.document.scripts.length,0);
    const record=JSON.parse(env.values.get('sc_analytics_consent_record'));
    assert.equal(record.choice,'accepted');
    assert.equal(record.version,'2026-12-12');
});
