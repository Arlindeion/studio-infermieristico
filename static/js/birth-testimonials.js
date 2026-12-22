(() => {
    'use strict';

    document.addEventListener('DOMContentLoaded', () => {
        const carousel = document.querySelector('[data-testimonial-carousel]');
        if (!carousel) return;

        const slides = Array.from(carousel.querySelectorAll('[data-testimonial-slide]'));
        const previousButton = carousel.querySelector('[data-testimonial-previous]');
        const nextButton = carousel.querySelector('[data-testimonial-next]');
        const toggleButton = carousel.querySelector('[data-testimonial-toggle]');
        const position = carousel.querySelector('[data-testimonial-position]');
        const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
        const interval = 12000;

        if (slides.length < 2 || !previousButton || !nextButton || !toggleButton || !position) return;

        carousel.classList.add('is-enhanced');
        let currentIndex = 0;
        let timer = null;
        let userPaused = reducedMotion.matches;
        let pointerInside = false;
        let focusInside = false;
        let carouselVisible = !('IntersectionObserver' in window);

        const updateToggleLabel = () => {
            toggleButton.textContent = userPaused ? 'Riprendi scorrimento' : 'Metti in pausa';
        };

        const showSlide = (nextIndex, announce = false) => {
            currentIndex = (nextIndex + slides.length) % slides.length;
            slides.forEach((slide, index) => {
                const isCurrent = index === currentIndex;
                slide.hidden = !isCurrent;
                slide.classList.remove('is-entering');
                if (isCurrent) {
                    void slide.offsetWidth;
                    slide.classList.add('is-entering');
                    window.setTimeout(() => slide.classList.remove('is-entering'), 450);
                }
            });
            position.textContent = `Recensione ${currentIndex + 1} di ${slides.length}`;
            position.setAttribute('aria-live', announce ? 'polite' : 'off');
        };

        const shouldRun = () => (
            !userPaused && !pointerInside && !focusInside && !document.hidden && carouselVisible
        );

        const scheduleNext = () => {
            window.clearTimeout(timer);
            if (!shouldRun()) return;
            timer = window.setTimeout(() => {
                showSlide(currentIndex + 1);
                scheduleNext();
            }, interval);
        };

        previousButton.addEventListener('click', () => {
            showSlide(currentIndex - 1, true);
            scheduleNext();
        });

        nextButton.addEventListener('click', () => {
            showSlide(currentIndex + 1, true);
            scheduleNext();
        });

        toggleButton.addEventListener('click', () => {
            userPaused = !userPaused;
            if (!userPaused) focusInside = false;
            updateToggleLabel();
            scheduleNext();
        });

        carousel.addEventListener('pointerenter', () => {
            pointerInside = true;
            scheduleNext();
        });

        carousel.addEventListener('pointerleave', () => {
            pointerInside = false;
            scheduleNext();
        });

        carousel.addEventListener('focusin', () => {
            focusInside = true;
            scheduleNext();
        });

        carousel.addEventListener('focusout', (event) => {
            if (event.relatedTarget && carousel.contains(event.relatedTarget)) return;
            focusInside = false;
            scheduleNext();
        });

        document.addEventListener('visibilitychange', scheduleNext);

        reducedMotion.addEventListener('change', (event) => {
            if (event.matches) userPaused = true;
            updateToggleLabel();
            scheduleNext();
        });

        if ('IntersectionObserver' in window) {
            const observer = new IntersectionObserver((entries) => {
                carouselVisible = entries[0]?.isIntersecting || false;
                scheduleNext();
            }, {threshold: 0.25});
            observer.observe(carousel);
        }

        showSlide(0);
        updateToggleLabel();
        scheduleNext();
    });
})();
