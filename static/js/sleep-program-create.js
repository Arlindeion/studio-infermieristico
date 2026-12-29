(() => {
    const picker = document.querySelector('[data-sleep-patient-picker]');
    const program = document.querySelector('[data-sleep-program-form]');
    const createForm = document.querySelector('[data-sleep-patient-create]');
    if (!picker || !program || !createForm) return;

    const search = document.getElementById('sleep-person-search');
    const status = document.getElementById('sleep-person-search-count');
    const results = picker.querySelector('[data-sleep-patient-results]');
    const family = program.querySelector('[data-sleep-family]');
    const children = program.querySelector('[data-sleep-children]');
    const createError = createForm.querySelector('[data-sleep-patient-create-error]');
    const questionnaireChild = program.querySelector('[data-questionnaire-child]');
    let timer;
    let pendingSearch;

    function updateSelection() {
        program.querySelector('[data-sleep-family-empty]').hidden = Boolean(family.children.length);
        program.querySelector('[data-sleep-children-empty]').hidden = Boolean(children.children.length);
        search.setCustomValidity('');
        if (questionnaireChild) {
            const previous = questionnaireChild.value;
            questionnaireChild.replaceChildren(new Option('Seleziona un bambino già aggiunto', ''));
            for (const row of children.children) {
                const personId = row.querySelector('input')?.value;
                const name = row.querySelector('span')?.textContent;
                if (personId && name) questionnaireChild.add(new Option(name, personId));
            }
            if (Array.from(questionnaireChild.options).some(option => option.value === previous)) questionnaireChild.value = previous;
        }
    }

    function action(label, name) {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'btn-azione';
        button.textContent = label;
        button.setAttribute('aria-label', label + ' ' + name);
        return button;
    }

    function selectPerson(person, role) {
        const isFamily = role === 'family';
        const list = isFamily ? family : children;
        if (isFamily) list.replaceChildren();
        const value = String(person.id);
        if (!Array.from(list.querySelectorAll('input')).some(input => input.value === value)) {
            const row = document.createElement('li');
            row.className = 'admin-inline-actions';
            const name = document.createElement('span');
            name.textContent = person.name;
            const input = document.createElement('input');
            input.type = 'hidden';
            input.name = isFamily ? 'family_persona_id' : 'child_persona_ids';
            input.value = value;
            const remove = action('Rimuovi', person.name);
            remove.dataset.removeSleepPatient = '';
            row.append(input, name, remove);
            list.append(row);
        }
        updateSelection();
        status.textContent = person.name + (isFamily ? ' selezionato come referente.' : ' aggiunto tra i bambini.');
    }

    function showResults(people) {
        results.replaceChildren();
        for (const person of people) {
            const row = document.createElement('li');
            row.className = 'admin-inline-actions';
            const name = document.createElement('strong');
            name.textContent = person.birth_date ? person.name + ' · ' + person.birth_date : person.name;

            if (picker.dataset.origin !== 'call') {
                const useAsFamily = action('Scegli come referente', person.name);
                useAsFamily.addEventListener('click', () => selectPerson(person, 'family'));
                row.append(useAsFamily);
            }
            const useAsChild = action('Aggiungi come bambino', person.name);
            useAsChild.addEventListener('click', () => selectPerson(person, 'child'));
            row.prepend(name);
            row.append(useAsChild);
            results.append(row);
        }
        results.hidden = people.length === 0;
    }

    function cancelSearch() {
        clearTimeout(timer);
        pendingSearch?.abort();
    }

    search.addEventListener('input', () => {
        cancelSearch();
        search.setCustomValidity('');
        showResults([]);
        const query = search.value.trim();
        if (query.length < 2) {
            status.textContent = 'Scrivi almeno due caratteri per cercare.';
            return;
        }

        status.textContent = 'Ricerca in corso…';
        const controller = new AbortController();
        pendingSearch = controller;
        timer = setTimeout(async () => {
            try {
                const response = await fetch(picker.dataset.searchUrl, {
                    method: 'POST',
                    headers: { Accept: 'application/json' },
                    body: new URLSearchParams({ q: query, _csrf_token: program.elements._csrf_token.value }),
                    signal: controller.signal,
                });
                if (!response.ok) throw new Error();
                const data = await response.json();
                if (controller.signal.aborted) return;
                showResults(data.people);
                status.textContent = data.more ? 'Mostro i primi risultati. Aggiungi un nome o un cognome per restringere la ricerca.'
                    : !data.people.length ? 'Nessun paziente trovato. Puoi creare una nuova anagrafica.'
                    : data.people.length === 1 ? 'Un paziente trovato.' : data.people.length + ' pazienti trovati.';
            } catch {
                if (!controller.signal.aborted) status.textContent = 'Ricerca non disponibile. Riprova.';
            }
        }, 250);
    });

    program.querySelector('[data-sleep-selection]').addEventListener('click', event => {
        const button = event.target.closest('[data-remove-sleep-patient]');
        if (!button) return;
        button.closest('li').remove();
        updateSelection();
        status.textContent = 'Paziente rimosso dalla selezione.';
        search.focus();
    });

    program.addEventListener('submit', event => {
        if (event.submitter?.value === 'draft' || (family.children.length && children.children.length)) return;
        event.preventDefault();
        search.setCustomValidity('Seleziona un referente e almeno un bambino.');
        search.reportValidity();
    });

    createForm.addEventListener('submit', async event => {
        event.preventDefault();
        const submit = createForm.querySelector('button[type="submit"]');
        submit.disabled = true;
        createError.hidden = true;
        try {
            const response = await fetch(createForm.action, {
                method: 'POST',
                headers: { Accept: 'application/json' },
                body: new FormData(createForm),
            });
            const data = await response.json();
            if (!response.ok) {
                createError.textContent = data.error || 'Non è stato possibile salvare il paziente.';
                createError.hidden = false;
                return;
            }
            cancelSearch();
            createForm.reset();
            createForm.closest('details').open = false;
            search.value = '';
            search.setCustomValidity('');
            showResults([data.person]);
            status.textContent = picker.dataset.origin === 'call'
                ? 'Paziente aggiunto all’anagrafica. Aggiungilo come bambino al percorso.'
                : 'Paziente aggiunto all’anagrafica. Scegli come collegarlo al percorso.';
            results.querySelector('button')?.focus();
        } catch {
            createError.textContent = 'Non è stato possibile verificare il salvataggio. Cerca il paziente prima di riprovare.';
            createError.hidden = false;
        } finally {
            submit.disabled = false;
        }
    });
})();
