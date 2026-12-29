document.addEventListener('DOMContentLoaded', function() {
    function routeLegacyBirthSection() {
        if (window.location.hash !== '#admin-percorsi-accompagnamento') return false;
        const url = new URL(window.location.href);
        if (url.searchParams.get('course_section') === 'birth-series') return false;
        url.searchParams.set('course_section', 'birth-series');
        window.location.replace(url.href);
        return true;
    }
    window.addEventListener('hashchange', routeLegacyBirthSection);
    if (routeLegacyBirthSection()) return;
    const appointmentForm = document.getElementById('admin-new-appointment-form');
    if (appointmentForm && window.location.hash === '#admin-new-appointment-form') {
        appointmentForm.closest('details')?.setAttribute('open', '');
    }
    const navigation = document.querySelector('.admin-shell-nav');
    if (!navigation) return;

    function routeLegacySleepCalls() {
        const callsUrl = navigation.dataset.legacySleepCallsUrl;
        if (callsUrl && window.location.hash === '#admin-call-sonno') {
            window.location.replace(callsUrl);
        }
    }
    window.addEventListener('hashchange', routeLegacySleepCalls);
    routeLegacySleepCalls();

    function revealActiveSection() {
        const active = navigation.querySelector('.admin-shell-nav-link.attivo');
        if (!active || navigation.scrollWidth <= navigation.clientWidth) return;
        active.scrollIntoView({
            behavior: 'auto',
            block: 'nearest',
            inline: 'center',
        });
    }

    revealActiveSection();
    navigation.addEventListener('click', function(event) {
        if (!event.target.closest('.admin-shell-nav-link')) return;
        window.requestAnimationFrame(revealActiveSection);
    });
});
