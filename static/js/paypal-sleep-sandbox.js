/* Sandbox only: render the Pay Later funding source, never the standard button. */
(function () {
    'use strict';
    const container = document.getElementById('paypal-paylater-container');
    const status = document.getElementById('paypal-sandbox-status');
    if (!container || !status) return;

    async function post(url, payload) {
        const response = await fetch(url, {
            method: 'POST', credentials: 'same-origin',
            headers: {'Content-Type': 'application/json', 'X-CSRF-Token': container.dataset.csrfToken},
            body: JSON.stringify(payload)
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'La verifica del pagamento non è riuscita.');
        return data;
    }

    async function capture(orderId) {
        status.textContent = 'Verifica del pagamento sandbox con PayPal…';
        const result = await post(container.dataset.captureUrl, {orderId: orderId});
        if (result.status === 'confirmed') window.location.reload();
    }

    const recheck = document.getElementById('paypal-sandbox-recheck');
    if (recheck) recheck.addEventListener('click', async function () {
        recheck.disabled = true;
        try { await capture(recheck.dataset.orderId); }
        catch (error) { status.textContent = error.message; }
        finally { recheck.disabled = false; }
    });

    if (!window.paypal || !window.paypal.Buttons) {
        status.textContent = 'Il collegamento a PayPal non è disponibile. Nessun pagamento è stato avviato.';
        return;
    }
    const button = window.paypal.Buttons({
        fundingSource: window.paypal.FUNDING.PAYLATER,
        style: {layout: 'vertical', shape: 'rect', color: 'gold'},
        createOrder: async function () {
            const order = await post(container.dataset.createUrl, {});
            status.textContent = 'Ordine sandbox preparato. Completa la scelta nell’ambiente PayPal.';
            if (recheck) recheck.dataset.orderId = order.orderId;
            return order.orderId;
        },
        onApprove: async function (data) {
            try { await capture(data.orderID); }
            catch (error) { status.textContent = error.message; }
        },
        onCancel: function () {
            status.textContent = 'Hai chiuso PayPal. Il pagamento non è confermato; puoi riprendere il tentativo.';
        },
        onError: function () {
            status.textContent = 'Il pagamento di prova non è stato completato. Verifica il tentativo prima di riprovare.';
        }
    });
    if (!button.isEligible()) {
        status.textContent = 'PayPal a rate non è disponibile per questo collaudo. Non mostriamo il pulsante PayPal ordinario.';
        return;
    }
    button.render(container).then(function () {
        status.textContent = 'Accedi con il conto personale sandbox per verificare le opzioni a rate.';
    }).catch(function () {
        status.textContent = 'Il pulsante PayPal non è disponibile. Nessun pagamento è stato avviato.';
    });
}());
