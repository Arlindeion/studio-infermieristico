# Documentazione del progetto

Questa cartella raccoglie la memoria stabile di S.C. Studio Infermieristico: contesto dell'attività, identità visiva, architettura del sito, decisioni e stato della roadmap.

`AGENTS.md` resta la fonte prevalente per le regole che devono essere rispettate durante gli interventi sul repository. Questa cartella deve spiegare il progetto e conservarne le decisioni senza trasformare il `README.md` tecnico o le conversazioni in fonti parallele e contraddittorie.

## Lavoro corrente

Per distinguere la vetrina pubblicata dal sito completo in collaudo, partire dalla [roadmap](ROADMAP.md). Per verificare un comportamento del ramo completo, consultare la [mappa dei flussi](SITE_MAP_AND_FLOWS.md) e le [decisioni commerciali e operative](DECISIONS.md). La [checklist di ottobre](PRE_GO_LIVE_CHECKLIST.md) e le [evidenze del 22 ottobre](VERIFICHE_RILASCIO_2026-10-22.md) si riferiscono alla candidata `3fe6033`.

## Ordine di lettura

1. [`PROJECT_BRIEF.md`](PROJECT_BRIEF.md) — attività, pubblici, servizi, posizionamento, obiettivi, campagna di validazione e vincoli economici.
2. [`BRAND_SYSTEM.md`](BRAND_SYSTEM.md) — palette, tipografia, fotografie, tono di voce e regole applicative dell'identità.
3. [`SITE_MAP_AND_FLOWS.md`](SITE_MAP_AND_FLOWS.md) — pagine, gerarchie, CTA e flussi distinti per corsi, consulenze, prestazioni e aziende.
4. [`ROADMAP.md`](ROADMAP.md) — stato corrente, obiettivi per il lancio e sviluppi successivi.
5. [`DECISIONS.md`](DECISIONS.md) — registro delle decisioni durevoli e delle relative motivazioni.
6. [`CONTENT_AND_ASSETS.md`](CONTENT_AND_ASSETS.md) — testi approvati, testimonianze, fotografie disponibili e materiali mancanti.
7. [`locandine.md`](locandine.md) — istruzioni per PDF, locandine digitali, annunci e materiali social coerenti con il sito.
8. [`MARKETING_PLAN.md`](MARKETING_PLAN.md) — strategia di acquisizione, ruolo dei canali, piano di lancio e misurazione.
9. [`reels-creator-system/README.md`](reels-creator-system/README.md) — sistema permanente, template, prompt, checklist e misurazione per i contenuti social.
10. [`reels-2026-08-03/README.md`](reels-2026-08-03/README.md) — handoff operativo per il creator dei contenuti del 3-9 agosto 2026.
11. [`META_SONNO_CAMPAIGN.md`](META_SONNO_CAMPAIGN.md) — piano esecutivo, script e misurazione del primo test Meta.
12. [`OPERATIONS.md`](OPERATIONS.md) — avvio, deploy, migrazioni, integrazioni e controlli operativi, senza credenziali.

Per i controlli automatici di qualità e sicurezza: [QUALITY_CI.md](QUALITY_CI.md).
Per il recupero delle notifiche dei corsi e le riserve con esito incerto: [COURSE_NOTIFICATIONS.md](COURSE_NOTIFICATIONS.md).
Per le sincronizzazioni persistenti dei corsi e degli incontri: [COURSE_CALENDAR.md](COURSE_CALENDAR.md).
Per il collaudo cumulativo delle patch e i rischi residui: [REFACTOR_ACCEPTANCE.md](REFACTOR_ACCEPTANCE.md).
Per la Dashboard Sonno: [specifica](DASHBOARD_SONNO.md) e [roadmap dedicata](DASHBOARD_SONNO_ROADMAP.md).
Per aggiornare le condizioni sonno senza sovrascrivere le copie accettate: [SLEEP_TERMS.md](SLEEP_TERMS.md).

## Fonti di verità

- `AGENTS.md`: regole tecniche, di prodotto, design e sicurezza.
- `docs/PROJECT_BRIEF.md`: fatti relativi all'attività e obiettivi strategici.
- `docs/BRAND_SYSTEM.md`: identità visiva e verbale approvata.
- `docs/SITE_MAP_AND_FLOWS.md`: comportamento atteso del sito e percorsi utente.
- `docs/ROADMAP.md`: priorità e stato di avanzamento.
- `docs/DECISIONS.md`: motivazioni delle scelte già approvate.
- `docs/CONTENT_AND_ASSETS.md`: stato di testi, fotografie e materiali.
- `docs/locandine.md`: regole applicative per locandine, PDF e materiali social.
- `docs/MARKETING_PLAN.md`: strategia di acquisizione, ruolo dei canali e piano di misurazione.
- `docs/OPERATIONS.md`: procedure tecniche e di produzione.
- `README.md`: installazione e utilizzo tecnico del repository.

In caso di contraddizione, non duplicare semplicemente la correzione in più file: aggiornare la fonte competente e sostituire altrove il contenuto ripetuto con un collegamento.

## Dati da non inserire

Non salvare in questa cartella:

- password, token, chiavi o contenuto del file `.env`;
- credenziali e file JSON degli account di servizio;
- database reali o dati identificativi di clienti e pazienti;
- testimonianze non autorizzate o documenti sanitari;
- URL privati di calendari e integrazioni.
