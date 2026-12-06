/* Local SDK v6 investigation: approval deliberately never captures an order. */
(async function () {
    'use strict';
    const container = document.getElementById('paypal-paylater-container');
    const status = document.getElementById('paypal-sandbox-status');
    if (!container || !status) return;
    try {
        const sdk = await window.paypal.createInstance({
            clientId: container.dataset.clientId,
            components: ['paypal-payments'], pageType: 'checkout', locale: 'it-IT'
        });
        const methods = await sdk.findEligibleMethods({
            currencyCode: 'EUR', countryCode: 'IT', amount: container.dataset.amount
        });
        if (!methods.isEligible('paylater')) {
            status.textContent = 'Pay Later non è disponibile per questa prova SDK v6. Nessun ordine avviato.';
            return;
        }
        const session = sdk.createPayLaterOneTimePaymentSession({
            onApprove: function () {
                status.textContent = 'Prova arrestata prima dell’incasso. Nessun pagamento viene acquisito da questa pagina.';
            },
            onCancel: function () {
                status.textContent = 'Sessione PayPal chiusa. Nessun pagamento confermato.';
            },
            onError: function () {
                status.textContent = 'La sessione Pay Later SDK v6 non è stata completata.';
            }
        });
        const button = container.querySelector('paypal-pay-later-button');
        const details = methods.getDetails('paylater');
        button.productCode = details.productCode;
        button.countryCode = details.countryCode;
        button.removeAttribute('hidden');
        button.addEventListener('click', async function () {
            status.textContent = 'Apertura della sessione Pay Later SDK v6. Fermati alla schermata di accesso.';
            const order = fetch(container.dataset.createUrl, {
                method: 'POST', credentials: 'same-origin',
                headers: {'Content-Type': 'application/json', 'X-CSRF-Token': container.dataset.csrfToken},
                body: '{}'
            }).then(async function (response) {
                const data = await response.json();
                if (!response.ok) throw new Error('Ordine di prova non disponibile.');
                return {orderId: data.orderId};
            });
            try {
                await session.start({presentationMode: 'popup'}, order);
            } catch (error) {
                status.textContent = 'Impossibile aprire la sessione Pay Later SDK v6. Nessun pagamento confermato.';
            }
        });
        status.textContent = 'Sessione Pay Later SDK v6 pronta. Apri PayPal e fermati alla schermata di accesso.';
    } catch (error) {
        status.textContent = 'Impossibile preparare Pay Later SDK v6. Nessun pagamento avviato.';
    }
}());
