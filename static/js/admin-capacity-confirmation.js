(() => {
    const dialog = document.querySelector('[data-capacity-dialog]');
    if (!dialog) return;
    if (typeof dialog.showModal === 'function') dialog.showModal();
    else dialog.setAttribute('open', '');
    dialog.addEventListener('cancel', () => window.location.assign(dialog.dataset.returnUrl));
})();
