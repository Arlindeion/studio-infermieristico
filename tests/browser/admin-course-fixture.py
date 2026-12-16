"""Disposable localhost fixture. Run with PYTHON_DOTENV_DISABLED=1 FLASK_SKIP_DOTENV=1 FLASK_ENV=testing; no live integrations."""
import os, sys
os.environ['FLASK_ENV']='testing'
os.environ['PYTHON_DOTENV_DISABLED']='1'
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import app as site
from werkzeug.security import generate_password_hash
site._riconciliazione_admin_se_necessaria=lambda:None
site.app.config.update(SESSION_COOKIE_SECURE=False)
with site.app.app_context():
 site.db.create_all()
 site.db.session.add(site.Admin(username='synthetic',password=generate_password_hash('local-only-browser-test')))
 for kind,title in [('bls-d','BLS sintetico'),('baby-first-aid','Baby sintetico'),('accompagnamento-nascita','Open day sintetico')]:
  c=site.Corso(tipo=kind,titolo=title,data='2099-12-01',ora='10:00',capienza_massima=6,stato='Aperto')
  site.db.session.add(c);site.db.session.flush()
  site.db.session.add(site.IscrizioneCorso(corso=c,corso_tipo=kind,corso_titolo=title,nome='Famiglia sintetica',telefono='0000000000',email='test@example.invalid',codice_fiscale='',stato='Confermato',tipo_richiesta='open_day' if kind=='accompagnamento-nascita' else 'iscrizione',dati_extra='{"offer_quote":{"balance_cents":3500}}'))
 site.db.session.add(site.PercorsoAccompagnamento(titolo='Percorso sintetico 9+1',slug='synthetic-birth',stato='Aperto',capienza_coppie=8,reminder_emails='[]'))

 import json
 c=site.Corso(tipo='incontro-sonno',titolo='Recupero sintetico',data='2099-12-10',ora='10:00',capienza_massima=6,stato='Aperto');site.db.session.add(c);site.db.session.flush()
 extra={'condizioni_corso_versione':site.catalog.RECOVERY_VERSION,'offer_quote':site.catalog.catalog_quote('incontro-sonno'),'recovery_pending':True,'full_cancel_d159':True}
 source=site.IscrizioneCorso(corso=c,corso_tipo=c.tipo,corso_titolo=c.titolo,nome='Recupero sintetico',codice_fiscale='',telefono='0000000000',email='test@example.invalid',stato='Annullato',dati_extra=json.dumps(extra));site.db.session.add(source);site.db.session.flush()
 site.db.session.add(site.CourseRecoveryInvitation(source_registration_id=source.id,edition_id=c.id,seats=1,token='synthetic-recovery-browser',send_status='Inviato'))

 path=site.PercorsoAccompagnamento.query.first()
 for n in range(1,11):site.db.session.add(site.IncontroAccompagnamento(percorso=path,numero=n,data='2099-12-20',ora='10:00',end_time='12:00',professionista='Professionista sintetico',tema='Incontro sintetico',luogo='Libreria' if n<10 else 'Farmacia'))
 site.db.session.add(site.Corso(tipo='incontro-sonno',titolo='Edizione recupero successiva sintetica',data='2099-12-17',ora='10:00',capienza_massima=6,stato='Aperto'))
 site.db.session.get(site.IscrizioneCorso,3).token_lista_attesa='synthetic-open-day-cancel'
 for kind, token in [('svezzamento', 'synthetic-weaning-recovery'), ('bls-d', 'synthetic-blsd-recovery')]:
  edition=site.Corso(tipo='laboratorio-infanzia' if kind=='svezzamento' else kind,titolo='Recupero '+kind,data='2099-12-24',ora='10:00',capienza_massima=8 if kind=='svezzamento' else 6,stato='Aperto')
  site.db.session.add(edition);site.db.session.flush()
  extra={'condizioni_corso_versione':site.catalog.RECOVERY_VERSION,'offer_quote':site.catalog.catalog_quote(kind, 2 if kind=='svezzamento' else 1, children=2),'recovery_pending':True,'full_cancel_d159':True}
  if kind=='svezzamento':extra['weaning_family']={'child_ids':['synthetic-child-1','synthetic-child-2'],'paid_cents':2500}
  else:
   from tests.billing_samples import ACADEMY_FORM
   extra['academy']={key: ACADEMY_FORM.get(key, 'Dato sintetico') for key, label, limit in site.ACADEMY_FIELDS}
  item=site.IscrizioneCorso(corso=edition,corso_tipo=kind,corso_titolo=edition.titolo,nome='Famiglia sintetica '+kind,codice_fiscale='',telefono='0000000000',email='test@example.invalid',stato='Annullato',dati_extra=json.dumps(extra))
  site.db.session.add(item);site.db.session.flush()
  site.db.session.add(site.CourseRecoveryInvitation(source_registration_id=item.id,edition_id=edition.id,seats=2 if kind=='svezzamento' else 1,token=token,send_status='Inviato'))
 site.mail.send=lambda message: None
 site.db.session.commit()
site.app.run(host='127.0.0.1',port=5080,use_reloader=False)
