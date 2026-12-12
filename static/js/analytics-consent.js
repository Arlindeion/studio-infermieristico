document.addEventListener('DOMContentLoaded', function() {
    const analyticsMeta = document.querySelector('meta[name="google-analytics-id"]');
    const pagePath = document.querySelector('meta[name="analytics-page-path"]');
    const pageUrl = document.querySelector('meta[name="analytics-page-url"]');
    const pageTitle = document.querySelector('meta[name="analytics-page-title"]');
    const preferencesButton = document.getElementById('cookie-preferences');
    const measurementId = analyticsMeta ? analyticsMeta.content.trim() : '';
    const storageKey = 'sc_analytics_consent';
    const recordKey = 'sc_analytics_consent_record';
    const consentVersion = '2026-12-12';
    const canTrackPage = pagePath && pageUrl && pageTitle && pagePath.content === window.location.pathname;
    const deniedConsent = {
        analytics_storage: 'denied',
        ad_storage: 'denied',
        ad_user_data: 'denied',
        ad_personalization: 'denied'
    };

    if (!measurementId) {
        return;
    }

    function readChoice() {
        try {
            const record = JSON.parse(localStorage.getItem(recordKey) || 'null');
            const expiresAt = new Date(record && record.at);
            expiresAt.setMonth(expiresAt.getMonth() + 6);
            if (!record || record.version !== consentVersion || !Number.isFinite(record.at)
                    || Date.now() - record.at < 0 || Date.now() >= expiresAt.getTime()
                    || !['accepted', 'rejected'].includes(record.choice)
                    || localStorage.getItem(storageKey) !== record.choice) return null;
            return record.choice;
        } catch (error) {
            return null;
        }
    }

    function storeChoice(choice) {
        try {
            localStorage.setItem(storageKey, choice);
            localStorage.setItem(recordKey, JSON.stringify({choice, version: consentVersion, at: Date.now()}));
        } catch (error) {
            // La scelta resta valida per la pagina corrente anche quando il
            // browser impedisce l'accesso allo storage.
        }
    }

    function updateConsent(analyticsStorage) {
        if (typeof window.gtag !== 'function') {
            return;
        }
        window.gtag('consent', 'update', {
            ...deniedConsent,
            analytics_storage: analyticsStorage
        });
    }

    function removeAnalyticsCookies() {
        document.cookie.split(';').forEach(function(cookie) {
            const name = cookie.split('=')[0].trim();
            if (!/^_ga(?:_|$)|^_gid$|^_gat(?:_|$)/.test(name)) {
                return;
            }
            document.cookie = name + '=; Max-Age=0; path=/; SameSite=Lax';
        });
    }

    function loadGoogleAnalytics() {
        if (!canTrackPage) return;
        window['ga-disable-' + measurementId] = false;
        if (window.gtag) {
            updateConsent('granted');
            return;
        }

        window.dataLayer = window.dataLayer || [];
        window.gtag = function() {
            window.dataLayer.push(arguments);
        };
        window.gtag('consent', 'default', deniedConsent);

        const script = document.createElement('script');
        script.async = true;
        script.src = 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(measurementId);
        document.head.appendChild(script);

        updateConsent('granted');
        window.gtag('js', new Date());
        let referrer = '';
        try {
            const source = new URL(document.referrer);
            if (source.protocol === 'https:' || source.protocol === 'http:') {
                referrer = source.origin + '/';
            }
        } catch (error) {
            // No referrer, or an unsupported URL: send no referring address.
        }
        window.gtag('config', measurementId, {
            page_location: pageUrl.content,
            page_title: pageTitle.content,
            page_referrer: referrer,
            allow_google_signals: false,
            allow_ad_personalization_signals: false,
            cookie_domain: 'none',
            cookie_expires: 15552000,
            cookie_update: false
        });
    }

    function removeBanner() {
        const existingBanner = document.querySelector('.cookie-banner');
        if (existingBanner) {
            existingBanner.remove();
        }
    }

    function saveChoice(choice) {
        storeChoice(choice);
        removeBanner();

        if (choice === 'accepted') {
            loadGoogleAnalytics();
        } else {
            window['ga-disable-' + measurementId] = true;
            updateConsent('denied');
            removeAnalyticsCookies();
        }
    }

    function showBanner() {
        removeBanner();

        const banner = document.createElement('div');
        banner.className = 'cookie-banner';
        banner.setAttribute('role', 'dialog');
        banner.setAttribute('aria-live', 'polite');
        banner.setAttribute('aria-label', 'Preferenze cookie');

        banner.innerHTML = [
            '<div class="cookie-banner-text">',
            '<strong>Le tue preferenze sui cookie</strong>',
            '<p>Utilizziamo cookie tecnici necessari al funzionamento del sito e, con il tuo consenso, cookie statistici per capire come viene utilizzato e migliorarlo. Puoi accettare o rifiutare i cookie facoltativi e modificare la scelta in qualsiasi momento. <a href="/privacy#cookie">Informativa privacy e cookie</a>.</p>',
            '</div>',
            '<div class="cookie-banner-actions">',
            '<button type="button" class="btn-cookie btn-cookie-secondary" data-cookie-choice="rejected">Rifiuta</button>',
            '<button type="button" class="btn-cookie btn-cookie-primary" data-cookie-choice="accepted">Accetta</button>',
            '</div>'
        ].join('');

        banner.addEventListener('click', function(event) {
            const choiceButton = event.target.closest('[data-cookie-choice]');
            if (!choiceButton) {
                return;
            }

            saveChoice(choiceButton.dataset.cookieChoice);
        });

        banner.addEventListener('keydown', function(event) {
            if (event.key === 'Escape') saveChoice('rejected');
        });
        document.body.appendChild(banner);
    }

    if (preferencesButton) {
        preferencesButton.addEventListener('click', showBanner);
    }

    const savedChoice = readChoice();

    if (savedChoice === 'accepted') {
        loadGoogleAnalytics();
    } else if (savedChoice !== 'rejected') {
        showBanner();
    }
});
