document.addEventListener('click', function (event) {
    const pagePath = document.querySelector('meta[name="analytics-page-path"]');
    if (!pagePath || pagePath.content !== window.location.pathname) return;
    const link = event.target.closest('[data-conversion]');
    let analyticsAccepted = false;
    try {
        analyticsAccepted = localStorage.getItem('sc_analytics_consent') === 'accepted';
    } catch (error) {
        analyticsAccepted = false;
    }
    if (!link || !analyticsAccepted || typeof window.gtag !== 'function') return;

    window.gtag('event', 'conversion_click', {
        conversion_name: link.dataset.conversion,
        page_path: pagePath.content
    });
});
