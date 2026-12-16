(() => {
    function toggle(group, visible) {
        if (!group) return;
        group.hidden = !visible;
        if (group.tagName === 'FIELDSET') group.disabled = !visible;
        else group.querySelectorAll('input, select, textarea').forEach(field => { field.disabled = !visible; });
    }

    document.querySelectorAll('[data-adult-count]').forEach(select => {
        function updatePeople() {
            const summary = select.form.querySelector('[data-group-total]');
            const n = Number(select.value);
            if (summary) {
                const quotes = JSON.parse(select.dataset.quotes);
                const quote = quotes[n - 1];
                summary.textContent = 'Quota totale ' + quote.total_cents / 100 + ' € · Acconto Nexi ' + quote.due_cents / 100 + ' € · Saldo ' + quote.balance_cents / 100 + ' €';
            }
            select.form.querySelectorAll('[data-group-person]').forEach(row => toggle(row, Number(row.dataset.groupPerson) <= n));
        }
        select.addEventListener('change', updatePeople);
        updatePeople();
    });
    const courseType = document.querySelector('#tipo-corso-admin');
    if (courseType) {
        const form = courseType.form;
        const series = form.querySelector('[data-birth-series]');
        const list = form.querySelector('[data-meeting-list]');
        const add = form.querySelector('[data-add-meeting]');
        function updateRows() {
            const rows = Array.from(list.children);
            rows.forEach((row, index) => {
                row.querySelector('[data-meeting-number]').textContent = String(index + 1);
                row.querySelector('[data-remove-meeting]').hidden = rows.length === 1;
            });
            add.disabled = rows.length >= 10;
        }
        add.addEventListener('click', () => {
            list.append(form.querySelector('[data-meeting-template]').content.cloneNode(true));
            updateRows();
            list.lastElementChild.querySelector('input').focus();
        });
        list.addEventListener('click', event => {
            if (event.target.matches('[data-remove-meeting]') && list.children.length > 1) {
                event.target.closest('[data-meeting-row]').remove();
                updateRows();
            }
        });
        function changeEdition() {
            const isSeries = courseType.value === 'birth-series';
            const capacity = form.elements.capienza_massima;
            const limit = courseType.selectedOptions[0]?.dataset.capacity;
            const summary = form.querySelector('[data-edition-standard]');
            if (summary) {
                summary.textContent = courseType.selectedOptions[0]?.dataset.price || '';
                if (limit) summary.textContent += ' Capienza standard: ' + limit + '.';
                if (courseType.value === 'disostruzione-pediatrica') summary.textContent += ' Aperto con 18 persone; chiude a 19 o 20.';
                if (courseType.value === 'accompagnamento-nascita') summary.textContent += ' Imposta i posti famiglia per questo open day.';
            }
            if (capacity) {
                if (limit) capacity.value = limit;
                capacity.readOnly = Boolean(limit);
                capacity.required = courseType.value === 'accompagnamento-nascita';
            }
            form.querySelectorAll('[data-single-edition]').forEach(group => {
                toggle(group, !isSeries && !(group.hasAttribute('data-paid-edition') && courseType.value !== 'laboratorio-infanzia'));
            });
            toggle(form.querySelector('[data-sleep-deadline]'), courseType.value === 'incontro-sonno');
            toggle(series, isSeries);
            toggle(form.querySelector('[data-academy-edition]'), courseType.value === 'bls-d');
        }
        courseType.addEventListener('change', changeEdition);
        changeEdition();
        updateRows();
    }

    document.querySelectorAll('select[name="academy_type"]').forEach(select => {
        function updateOther() {
            const other = select.closest('form').querySelector('[data-academy-other]');
            toggle(other, select.value === 'Altro');
            other.querySelector('input').required = select.value === 'Altro';
        }
        select.addEventListener('change', updateOther);
        updateOther();
    });

    document.querySelectorAll('[data-course-submit]').forEach(submit => {
        const form = submit.form;
        const kind = submit.dataset.courseSubmit;
        function updateSubmit() {
            const date = form.elements.data_corso;
            if (!date.value) {
                submit.textContent = 'Seleziona una data';
                submit.disabled = true;
                return;
            }

            const {seatLimit, payable} = date.selectedOptions[0].dataset;
            let seats = 1;
            if (date.selectedOptions[0].dataset.weaning === '1') {
                seats = Number(form.elements.weaning_children.value);
            } else if (kind === 'baby-first-aid' || kind === 'bls-d') {
                seats = Number(form.elements.adult_count.value);
            } else if (kind === 'disostruzione-pediatrica' && form.elements.partecipazione.value.startsWith('Coppia')) {
                seats = 2;
            }
            const waiting = seatLimit !== '' && seats > Number(seatLimit);
            submit.disabled = !waiting && payable !== '1';
            if (waiting) submit.textContent = 'Richiedi un posto in lista d’attesa';
            else if (submit.disabled) submit.textContent = 'Pagamento online non disponibile';
            else submit.textContent = 'Prosegui al pagamento Nexi';
        }
        form.addEventListener('change', updateSubmit);
        updateSubmit();
    });

    document.querySelectorAll('[data-course-date-select], #manual-course-id').forEach(select => {
        const form = select.form;
        const manual = select.id === 'manual-course-id';
        const flow = form.elements.tipo_richiesta;
        function update() {
            const option = select.selectedOptions[0];
            const weaning = option?.dataset.weaning === '1';
            const termsLink = form.querySelector('[data-course-terms-link]');
            if (termsLink && form.querySelector('[data-weaning-fields]')) {
                termsLink.href = weaning ? '/condizioni-svezzamento' : '/condizioni-laboratori';
            }
            const academy = option?.dataset.corsoTipo === 'bls-d';
            const openDay = option?.dataset.corsoTipo === 'accompagnamento-nascita';
            if (manual && openDay && flow.value !== 'ricontatto') flow.value = 'open_day';
            const paid = manual && !!select.value && !openDay && flow.value !== 'ricontatto';
            if (manual) {
                const individualEntry = paid && (academy || option.dataset.corsoTipo === 'baby-first-aid');
                const countedParticipation = paid && ['disostruzione-pediatrica', 'incontro-sonno'].includes(option.dataset.corsoTipo);
                const seats = form.elements.posti;
                seats.readOnly = individualEntry || countedParticipation || (paid && weaning);
                if (individualEntry) seats.value = '1';
                if (paid && weaning) seats.value = form.elements.weaning_children.value;
                toggle(form.querySelector('[data-individual-entry-note]'), individualEntry);
                toggle(form.elements.partecipazione.closest('.form-gruppo'), !individualEntry && !countedParticipation && !(paid && weaning));
                toggle(form.querySelector('[data-manual-participant-count]'), countedParticipation);
                if (countedParticipation) {
                    const count = Number(form.elements.participant_count.value);
                    seats.value = option.dataset.corsoTipo === 'incontro-sonno' ? '1' : String(count);
                }
                toggle(form.querySelector('[data-academy-participant]'), paid && academy);
                toggle(form.querySelector('[data-manual-payment]'), paid);
                toggle(form.querySelector('[data-invoice-fields]'), paid);
                toggle(form.querySelector('[data-weaning-admin-note]'), paid && weaning);
                form.elements.email.required = paid;
                const name = form.elements.nome;
                if (name) toggle(name.closest('.form-gruppo'), !(paid && academy));
                const status = form.elements.stato;
                if (status && paid) status.value = 'Confermato';
                if (status) toggle(status.closest('.form-gruppo'), !paid);
                const child = form.elements.nome_bambino;
                if (child) toggle(child.closest('.form-riga'), !weaning);
            }
            toggle(form.querySelector('[data-general-child-fields]'), !weaning);
            toggle(form.querySelector('[data-generic-registration-confirmation]'), !weaning);
            toggle(form.querySelector('[data-weaning-fields]'), weaning && (!manual || paid));
            const family = form.querySelector('[data-weaning-fields]');
            if (family) {
                const childCount = Number(form.elements.weaning_children.value);
                const quotes = JSON.parse(family.dataset.weaningQuotes);
                const quote = quotes[form.elements.weaning_adults.value + ':' + childCount];
                family.querySelector('[data-weaning-total]').textContent = 'Quota totale ' + quote.total_cents / 100 + ' € · Acconto ' + quote.due_cents / 100 + ' € · Saldo in presenza ' + quote.balance_cents / 100 + ' €';
                family.querySelectorAll('[data-weaning-child]').forEach(group => {
                    toggle(group, weaning && (!manual || paid) && Number(group.dataset.weaningChild) <= childCount);
                    group.querySelectorAll('[data-weaning-required]').forEach(field => {field.required = true;});
                });
            }
            form.querySelectorAll('[data-show-for]').forEach(group => {
                const parent = form.elements[group.dataset.showFor];
                toggle(group, !parent.matches(':disabled') && parent.value === group.dataset.value);
            });
        }
        form.addEventListener('change', update);
        update();
    });
})();
