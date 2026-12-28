document.addEventListener('DOMContentLoaded', () => {
    let dirty = false;
    let submitting = false;
    const form = document.querySelector('.sleep-family-form');
    const saveStatus = form?.querySelector('[data-sleep-save-status]');
    if (form && saveStatus) {
        let autosaveTimer = null;
        let autosavePending = false;
        let autosaveQueued = false;
        let autosaveRevision = 0;
        let retryDelay = 2000;
        const draftNode = document.getElementById('sleep-resumable-draft');
        if (draftNode) {
            try {
                const draft = JSON.parse(draftNode.textContent || '{}');
                const restoreRows = (group, label) => {
                    const list = form.querySelector(`[data-${group}-list]`);
                    const template = form.querySelector(`[data-${group}-template]`);
                    if (!list || !template) return;
                    const names = Array.from(template.content.querySelectorAll('[name]'), (field) => field.name);
                    const rowCount = Math.min(30, Math.max(0, ...names.map((name) =>
                        Array.isArray(draft[name]) ? draft[name].length : 0)));
                    list.replaceChildren();
                    for (let index = 0; index < rowCount; index += 1) {
                        const fragment = template.content.cloneNode(true);
                        const row = fragment.querySelector(`.sleep-${group}-row`);
                        if (!row) break;
                        row.querySelector('legend').textContent = `${label} ${index + 1}`;
                        list.append(fragment);
                    }
                };
                restoreRows('nap', 'Riposino');
                restoreRows('night', 'Risveglio');
                // Unchecked checkboxes are not serialized by FormData.
                form.querySelectorAll('input[type="checkbox"]').forEach((control) => { control.checked = false; });
                Object.entries(draft).forEach(([name, values]) => {
                    const controls = Array.from(form.querySelectorAll(`[name="${CSS.escape(name)}"]`));
                    if (!controls.length) return;
                    const list = Array.isArray(values) ? values : [values];
                    controls.forEach((control, index) => {
                        if (control.type === 'checkbox') control.checked = list.includes(control.value);
                        else if (list[index] !== undefined) control.value = list[index];
                    });
                });
                saveStatus.textContent = 'Bozza ripresa. Le modifiche successive si salveranno automaticamente.';
            } catch (_error) {
                saveStatus.textContent = 'Non è stato possibile riprendere la bozza. Controlla la connessione e ricarica la pagina.';
            }
        }
        const scheduleAutosave = (delay) => {
            clearTimeout(autosaveTimer);
            autosaveTimer = setTimeout(autosave, delay);
        };
        const autosave = async () => {
            if (submitting || !dirty) return;
            if (autosavePending) {
                autosaveQueued = true;
                return;
            }
            if (!form.dataset.autosaveUrl || !navigator.onLine) {
                saveStatus.textContent = 'Connessione assente: la bozza resta solo in questa pagina finché non torna la rete.';
                return;
            }
            autosavePending = true;
            const savedRevision = autosaveRevision;
            let retry = false;
            try {
                const response = await fetch(form.dataset.autosaveUrl, {
                    method: 'POST', body: new FormData(form), credentials: 'same-origin',
                    headers: { 'X-Requested-With': 'XMLHttpRequest' },
                });
                if (!response.ok) {
                    retry = response.status === 409 || response.status === 429 || response.status >= 500;
                    dirty = true;
                    saveStatus.textContent = retry
                        ? 'Salvataggio automatico non riuscito. Riproveremo; lascia aperta la pagina.'
                        : 'Non è stato possibile salvare la bozza. Lascia aperta la pagina e prova «Salva giornata».';
                    return;
                }
                retryDelay = 2000;
                dirty = savedRevision !== autosaveRevision;
                saveStatus.textContent = dirty
                    ? 'Una bozza è stata salvata; ci sono modifiche più recenti in attesa di salvataggio.'
                    : 'Bozza salvata automaticamente. Premi «Salva giornata» per registrarla nel diario.';
            } catch (_error) {
                dirty = true;
                retry = true;
                saveStatus.textContent = 'Salvataggio automatico non riuscito. Riproveremo; lascia aperta la pagina finché non compare la conferma.';
            } finally {
                autosavePending = false;
                if (autosaveQueued) {
                    autosaveQueued = false;
                    if (!retry && dirty && !submitting) scheduleAutosave(100);
                }
                if (retry && navigator.onLine && !submitting) {
                    scheduleAutosave(retryDelay);
                    retryDelay = Math.min(retryDelay * 2, 30000);
                }
            }
        };
        const markDirty = () => {
            autosaveRevision += 1;
            dirty = true;
            saveStatus.textContent = navigator.onLine
                ? 'Salvataggio automatico in corso…'
                : 'Connessione assente. I dati restano temporaneamente in questa pagina: attendi che torni online e poi salva.';
            retryDelay = 2000;
            scheduleAutosave(800);
        };
        form.addEventListener('input', markDirty);
        form.addEventListener('change', markDirty);
        form.addEventListener('submit', (event) => {
            if (!navigator.onLine) {
                event.preventDefault();
                saveStatus.textContent = 'Connessione assente: il salvataggio non è partito. Lascia aperta la pagina e riprova quando torni online.';
                saveStatus.setAttribute('role', 'alert');
                return;
            }
            submitting = true;
            clearTimeout(autosaveTimer);
            saveStatus.textContent = 'Salvataggio in corso…';
        });
        window.addEventListener('offline', () => {
            saveStatus.textContent = dirty
                ? 'Connessione assente. Le modifiche non salvate restano in questa pagina: non chiuderla.'
                : 'Connessione assente. Potrai salvare quando torni online.';
            saveStatus.setAttribute('role', dirty ? 'alert' : 'status');
        });
        window.addEventListener('online', () => {
            saveStatus.textContent = dirty
                ? 'Connessione ripristinata. Le modifiche sono ancora da salvare: premi «Salva giornata».'
                : 'Connessione ripristinata.';
            saveStatus.setAttribute('role', 'status');
            if (dirty && !submitting) scheduleAutosave(100);
        });
        window.addEventListener('beforeunload', (event) => {
            if ((!dirty && !autosavePending) || submitting) return;
            event.preventDefault();
            event.returnValue = '';
        });
    }
    document.querySelectorAll('[data-nap-list]').forEach((list) => {
        const form = list.closest('form');
        const template = form?.querySelector('[data-nap-template]');
        const addButton = form?.querySelector('[data-add-nap]');
        if (!template || !addButton) return;
        const saveStatus = form.querySelector('[data-sleep-save-status]');
        const markStructureChanged = () => {
            form.dispatchEvent(new Event('input', { bubbles: true }));
            if (saveStatus) saveStatus.textContent = 'Modifiche non ancora salvate. Puoi continuare e salvare quando vuoi.';
        };

        addButton.addEventListener('click', () => {
            const fragment = template.content.cloneNode(true);
            const row = fragment.querySelector('.sleep-nap-row');
            const number = list.querySelectorAll('.sleep-nap-row').length + 1;
            row.querySelector('legend').textContent = `Riposino ${number}`;
            list.append(fragment);
            markStructureChanged();
            row.querySelector('input, select, textarea')?.focus();
        });

        list.addEventListener('click', (event) => {
            const button = event.target.closest('[data-remove-nap]');
            if (!button) return;
            button.closest('.sleep-nap-row')?.remove();
            markStructureChanged();
            list.querySelectorAll('.sleep-nap-row legend').forEach((legend, index) => {
                legend.textContent = `Riposino ${index + 1}`;
            });
        });
    });
    document.querySelectorAll('[data-night-list]').forEach((list) => {
        const form = list.closest('form');
        const template = form?.querySelector('[data-night-template]');
        const addButton = form?.querySelector('[data-add-night]');
        if (!template || !addButton) return;
        const saveStatus = form.querySelector('[data-sleep-save-status]');
        const markStructureChanged = () => {
            form.dispatchEvent(new Event('input', { bubbles: true }));
            if (saveStatus) saveStatus.textContent = 'Modifiche non ancora salvate. Puoi continuare e salvare quando vuoi.';
        };
        addButton.addEventListener('click', () => {
            const fragment = template.content.cloneNode(true);
            const row = fragment.querySelector('.sleep-night-row');
            row.querySelector('legend').textContent = `Risveglio ${list.querySelectorAll('.sleep-night-row').length + 1}`;
            list.append(fragment);
            markStructureChanged();
            row.querySelector('input, select, textarea')?.focus();
        });
        list.addEventListener('click', (event) => {
            const button = event.target.closest('[data-remove-night]');
            if (!button) return;
            button.closest('.sleep-night-row')?.remove();
            markStructureChanged();
            list.querySelectorAll('.sleep-night-row legend').forEach((legend, index) => {
                legend.textContent = `Risveglio ${index + 1}`;
            });
        });
    });

    const mergedData = document.getElementById('sleep-stale-merged');
    const latestData = document.getElementById('sleep-stale-latest');
    if (form && mergedData && latestData) {
        let mergedSnapshot;
        let latestSnapshot;
        try {
            mergedSnapshot = JSON.parse(mergedData.textContent);
            latestSnapshot = JSON.parse(latestData.textContent);
        } catch (_error) {
            mergedSnapshot = null;
            latestSnapshot = null;
        }

        const parseList = (value) => {
            try {
                const parsed = JSON.parse(value || '[]');
                return Array.isArray(parsed) ? parsed : [];
            } catch (_error) {
                return [];
            }
        };

        const setNamed = (scope, name, value) => {
            const named = scope.elements?.namedItem(name) ?? scope.querySelector?.(`[name="${CSS.escape(name)}"]`);
            if (!named) return;
            const controls = typeof named.length === 'number' && !named.tagName
                ? Array.from(named)
                : [named];
            if (controls[0]?.type === 'checkbox') {
                const selected = new Set(Array.isArray(value) ? value.map(String) : []);
                controls.forEach((control) => { control.checked = selected.has(control.value); });
            } else {
                controls.forEach((control) => { control.value = value == null ? '' : String(value); });
            }
        };

        const replaceRows = (group, rows) => {
            const isNap = group === 'naps';
            const list = form.querySelector(isNap ? '[data-nap-list]' : '[data-night-list]');
            const template = form.querySelector(isNap ? '[data-nap-template]' : '[data-night-template]');
            if (!list || !template) return;
            list.replaceChildren();
            rows.forEach((values, index) => {
                const fragment = template.content.cloneNode(true);
                const row = fragment.querySelector(isNap ? '.sleep-nap-row' : '.sleep-night-row');
                const legend = row?.querySelector('legend');
                if (!row) return;
                if (legend) legend.textContent = `${isNap ? 'Riposino' : 'Risveglio'} ${index + 1}`;
                Object.entries(values || {}).forEach(([name, value]) => setNamed(row, name, value));
                list.append(fragment);
            });
        };

        const applyField = (snapshot, key) => {
            if (!snapshot) return;
            const fields = snapshot.fields || {};
            if (key === 'naps' || key === 'nights') {
                replaceRows(key, snapshot[key] || []);
                return;
            }
            if (key.startsWith('assessment:')) {
                let answers = {};
                try { answers = JSON.parse(fields.self_assessment_answers || '{}'); } catch (_error) { answers = {}; }
                const questionId = key.slice('assessment:'.length);
                setNamed(form, `assessment_${questionId}`, answers[questionId] || '');
                return;
            }
            if (key === 'special_events' || key === 'helpful_methods') {
                setNamed(form, key, parseList(fields[key]));
                return;
            }
            if (key === 'self_assessment_answers') {
                let answers = {};
                try { answers = JSON.parse(fields[key] || '{}'); } catch (_error) { answers = {}; }
                form.querySelectorAll('[name^="assessment_"]').forEach((control) => { control.value = ''; });
                Object.entries(answers).forEach(([questionId, answer]) => {
                    setNamed(form, `assessment_${questionId}`, answer);
                });
                return;
            }
            setNamed(form, key, fields[key] || '');
        };

        const applySnapshot = (snapshot) => {
            if (!snapshot) return;
            Object.keys(snapshot.fields || {}).forEach((key) => applyField(snapshot, key));
            replaceRows('naps', snapshot.naps || []);
            replaceRows('nights', snapshot.nights || []);
        };

        applySnapshot(mergedSnapshot);
        dirty = true;
        if (saveStatus) {
            saveStatus.textContent = 'Le modifiche indipendenti sono state unite. Controlla il modulo e salva per applicare le scelte sui conflitti.';
        }
        document.querySelectorAll('[data-conflict-use-latest]').forEach((button) => {
            button.addEventListener('click', () => {
                const key = button.dataset.conflictUseLatest;
                applyField(latestSnapshot, key);
                const status = document.querySelector(`[data-conflict-choice="${CSS.escape(key)}"]`);
                if (status) status.textContent = 'Nel modulo: versione salvata dall’altro caregiver';
                if (saveStatus) {
                    saveStatus.textContent = 'Hai scelto i dati salvati per questo conflitto. Controlla il modulo e salva la giornata.';
                    saveStatus.setAttribute('role', 'status');
                }
            });
        });
        document.querySelectorAll('[data-conflict-keep-mine]').forEach((button) => {
            button.addEventListener('click', () => {
                const key = button.dataset.conflictKeepMine;
                applyField(mergedSnapshot, key);
                const status = document.querySelector(`[data-conflict-choice="${CSS.escape(key)}"]`);
                if (status) status.textContent = 'Nel modulo: la tua modifica';
                if (saveStatus) {
                    saveStatus.textContent = 'Hai mantenuto la tua modifica per questo conflitto. Controlla il modulo e salva la giornata.';
                    saveStatus.setAttribute('role', 'status');
                }
            });
        });
    }
});
