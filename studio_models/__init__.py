"""Public ORM registry; importing it does not create an app or a database."""

from .base import db, DURATA_SLOT_MINUTI, DURATA_CORSO_DEFAULT_ORE, utc_now
from .accounts import (
    Admin,
)
from .agenda import (
    Appuntamento,
    BloccoAgenda,
    CallSonno,
    PropostaSlot,
    QuestionarioSonno,
)
from .payments import (
    NexiPaymentAttempt,
    SandboxCoursePaymentAttempt,
    SandboxPaymentAttempt,
)
from .courses import (
    CourseRecoveryInvitation,
    CourseReceipt,
    CourseReminder,
    AutorizzazioneImmagini,
    Corso,
    IncontroAccompagnamento,
    IscrizioneCorso,
    PercorsoAccompagnamento,
    PresenzaAccompagnamento,
    RichiestaAzienda,
)
from .patients import (
    PatientContactReview,
    CalendarPatientDecision,
    CollegamentoPersona,
    ConsensoPrivacyPaziente,
    FusionePersona,
    Persona,
    PersonaCorso,
    RecapitoPersona,
    RelazionePersona,
    SegnalazioneDuplicato,
)
from .operations import (
    AgendaDelivery,
    AttivitaAdmin,
    EmailOperativa,
    NotaAdmin,
    RegistroEvento,
    RegistroModifica,
)
from .practice_history import patient_practices
from .withdrawals import SleepWithdrawal
from .sleep_contracts import SleepContractRecord

__all__ = [
    'SleepContractRecord',
    'SleepWithdrawal',
    'AgendaDelivery',
    'CourseRecoveryInvitation',
    'CourseReceipt',
    'CourseReminder',
    'PatientContactReview',
    'NexiPaymentAttempt',
    'Admin',
    'Appuntamento',
    'AttivitaAdmin',
    'AutorizzazioneImmagini',
    'BloccoAgenda',
    'CalendarPatientDecision',
    'CallSonno',
    'CollegamentoPersona',
    'ConsensoPrivacyPaziente',
    'Corso',
    'DURATA_CORSO_DEFAULT_ORE',
    'DURATA_SLOT_MINUTI',
    'EmailOperativa',
    'FusionePersona',
    'IncontroAccompagnamento',
    'IscrizioneCorso',
    'NotaAdmin',
    'PercorsoAccompagnamento',
    'Persona',
    'PersonaCorso',
    'PresenzaAccompagnamento',
    'PropostaSlot',
    'QuestionarioSonno',
    'RecapitoPersona',
    'RegistroEvento',
    'RegistroModifica',
    'RelazionePersona',
    'RichiestaAzienda',
    'SandboxCoursePaymentAttempt',
    'SandboxPaymentAttempt',
    'SegnalazioneDuplicato',
    'db',
    'patient_practices',
    'utc_now',
]
