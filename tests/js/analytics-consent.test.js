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
            if (options.storageUnavailable) throw new Error('Storage unavailable');
            return values.has(key) ? values.get(key) : null;
        },
        setItem(key, value) {
            if (options.storageUnavailable || options.writeFails) throw new Error('Storage write failed');
            values.set(key, String(value));
        },
        removeItem(key) {
            if (options.storageUnavailable) throw new Error('Storage unavailable');
            values.delete(key);
        }
    };
    const window = new FakeEventTarget();
    window.location = {pathname: options.pathname || '/consulenze-online', reload() {window.reloads = (window.reloads || 0) + 1;}};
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
    const {document, window, localStorage} = createConsentEnvironment({savedChoice, ...options});
    const calls = [];
    window.gtag = (...args) => {calls.push(args);};
    vm.runInNewContext(conversionScript, {document, localStorage, window});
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
    assert.ok(env.document.banner);
    clickCookieChoice(env,'accepted');
    assert.equal(env.document.scripts.length,0);
    const record=JSON.parse(env.values.get('sc_analytics_consent_record'));
    assert.equal(record.choice,'accepted');
    assert.equal(record.version,'2026-12-12');
});

test('la revoca scarica il tag già inizializzato tramite ricaricamento', () => {
    const env = createConsentEnvironment({savedChoice: 'accepted'});
    env.document.preferences.dispatch('click');
    clickCookieChoice(env, 'rejected');
    assert.equal(env.window.reloads, 1);
    const fresh = createConsentEnvironment({savedChoice:'rejected'});
    assert.equal(fresh.document.scripts.length, 0);
    assert.equal(fresh.window.gtag, undefined);
});

test('rifiutare prima del caricamento non ricarica la pagina', () => {
    const env = createConsentEnvironment();
    clickCookieChoice(env, 'rejected');
    assert.equal(env.window.reloads || 0, 0);
    assert.equal(env.document.scripts.length, 0);
});

test('conversioni escluse con scelta scaduta, incoerente o priva di prova anche se gtag è presente', () => {
    for (const options of [{ageDays:190}, {legacyChoice:true}, {consentVersion:'2026-01-01'}, {ageDays:-1}]) {
        assert.equal(runConversionTracking('accepted', options).length, 0);
    }
});

test('i cookie GA hanno durata massima e non si rinnovano ad ogni visita', () => {
    const env = createConsentEnvironment({savedChoice:'accepted'});
    const config = gtagCalls(env.window).find(call => call[0] === 'config')[2];
    assert.equal(config.cookie_expires, 15552000);
    assert.equal(config.cookie_update, false);
});

test('il banner usa testo generale, informativa e comandi accetta/rifiuta', () => {
    const env = createConsentEnvironment();
    const html = env.document.banner.innerHTML;
    assert.match(html, /Le tue preferenze sui cookie/);
    assert.match(html, /cookie tecnici/);
    assert.match(html, /href="\/privacy#cookie"/);
    assert.match(html, />Accetta<\/button>/);
    assert.match(html, />Rifiuta<\/button>/);
    assert.doesNotMatch(html, /Google Analytics/);
});

test('una revoca con storage non scrivibile non riattiva il consenso precedente', () => {
    const env = createConsentEnvironment({savedChoice:'accepted', writeFails:true});
    env.document.preferences.dispatch('click');
    clickCookieChoice(env, 'rejected');
    assert.equal(env.window['ga-disable-G-TEST123'], true);
    assert.equal(env.window.scAnalyticsConsent.isAccepted(), false);
    assert.equal(env.window.reloads || 0, 0);
    assert.equal(env.values.has('sc_analytics_consent'), false);
});

test('lo storage bloccato non impedisce di scegliere per la pagina corrente', () => {
    const env = createConsentEnvironment({storageUnavailable:true});
    assert.equal(env.document.scripts.length, 0);
    clickCookieChoice(env, 'accepted');
    assert.equal(env.document.scripts.length, 1);
    assert.equal(env.window.scAnalyticsConsent.isAccepted(), true);
    env.document.preferences.dispatch('click');
    clickCookieChoice(env, 'rejected');
    assert.equal(env.window.scAnalyticsConsent.isAccepted(), false);
});

test('la revoca in un’altra scheda interrompe il tag già inizializzato', () => {
    const env = createConsentEnvironment({savedChoice:'accepted',cookies:'_ga=synthetic'});
    env.values.set('sc_analytics_consent','rejected');
    env.values.set('sc_analytics_consent_record',JSON.stringify({choice:'rejected',version:'2026-12-12',at:Date.now()}));
    env.window.dispatch('storage',{key:'sc_analytics_consent_record'});
    assert.equal(env.window['ga-disable-G-TEST123'],true);
    assert.equal(env.window.reloads,1);
    assert.equal(env.window.scAnalyticsConsent.isAccepted(),false);
    assert.ok(env.document.cookieWrites.some(value=>value.startsWith('_ga=')));
});

test('cancellare le preferenze da un’altra scheda ferma Analytics e richiede una nuova scelta', () => {
    const env = createConsentEnvironment({savedChoice:'accepted'});
    env.values.clear();
    env.window.dispatch('storage',{key:null});
    assert.equal(env.window['ga-disable-G-TEST123'],true);
    assert.equal(env.window.reloads,1);
    assert.equal(env.window.scAnalyticsConsent.isAccepted(),false);
});

test('accettazione da un’altra scheda carica soltanto pagine pubbliche misurabili', () => {
    for (const privatePage of [false,true]) {
        const env = createConsentEnvironment({savedChoice:'rejected',privatePage});
        env.values.set('sc_analytics_consent','accepted');
        env.values.set('sc_analytics_consent_record',JSON.stringify({choice:'accepted',version:'2026-12-12',at:Date.now()}));
        env.window.dispatch('storage',{key:'sc_analytics_consent_record'});
        assert.equal(env.document.scripts.length,privatePage?0:1);
    }
});
