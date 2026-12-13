"""Versioned family composition and deposit allocation for D-151 workshops."""
from copy import deepcopy

from course_catalog import WEANING_VERSION, catalog_quote


def new_family(details, quote, payment=None):
    paid = 0
    if payment == 'Acconto saldato':
        paid = quote['due_cents']
    elif payment == 'Pagamento già effettuato':
        paid = quote['total_cents']
    elif payment == 'Pagamento il giorno del corso':
        paid = 0
    return dict(version=WEANING_VERSION, adults=details['adult_count'],
                child_ids=[child['id'] for child in details['children']], quote=deepcopy(quote),
                paid_cents=paid, deposit_paid_cents=min(paid, quote['due_cents']))


def reduce_family(extra, adults, child_ids, timely, at, origin_course_id):
    """Return a new accounting snapshot; never rewrite accepted terms or the paid order."""
    family = extra.get('weaning_family')
    if not family or family.get('version') != WEANING_VERSION:
        raise ValueError('Le condizioni storiche richiedono una verifica manuale; nessun ricalcolo automatico.')
    if (adults not in (1, 2) or adults > family['adults'] or not child_ids
            or len(set(child_ids)) != len(child_ids) or not set(child_ids).issubset(family['child_ids'])
            or (adults == family['adults'] and set(child_ids) == set(family['child_ids']))):
        raise ValueError('Indica una riduzione degli adulti o dei bambini già iscritti, senza azzerare la famiglia.')
    quote = catalog_quote('svezzamento', adults, children=len(child_ids))
    paid = family['paid_cents']
    excess = max(family['deposit_paid_cents'] - quote['due_cents'], 0)
    retained = paid - excess
    result = deepcopy(extra)
    result['weaning_family'] = dict(family, adults=adults, child_ids=sorted(child_ids), quote=quote,
                                    paid_cents=retained, deposit_paid_cents=family['deposit_paid_cents'] - excess)
    result['balance_cents'] = max(quote['total_cents'] - retained, 0)
    result['settlement_review_cents'] = max(retained - quote['total_cents'], 0)
    result.setdefault('weaning_reductions', []).append(dict(
        at=at, origin_course_id=origin_course_id, before=deepcopy(family),
        adults=adults, child_ids=sorted(child_ids), quote=quote, notice_respected=timely,
        credit_cents=excess if timely else 0, forfeited_cents=0 if timely else excess,
        credit_status='pending' if timely and excess else 'none'))
    return result
