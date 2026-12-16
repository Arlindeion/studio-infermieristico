"""Read-side appointment queries with an explicit session/model dependency."""


def load_appointments(session, model, selected_filter, today_iso):
    """Return the existing appointment list and pending badge, without writes."""
    base = session.query(model)
    pending = base.filter(model.stato == 'In attesa')
    if selected_filter == 'in_attesa':
        rows = pending.order_by(model.data, model.ora).all()
        return rows, len(rows)
    pending_count = pending.count()
    if selected_filter == 'confermati':
        rows = base.filter(model.stato == 'Confermato', model.data >= today_iso)
    elif selected_filter == 'annullati':
        rows = base.filter(model.stato == 'Annullato')
    elif selected_filter == 'passati':
        rows = base.filter(model.data < today_iso, model.stato != 'Annullato')
        return rows.order_by(model.data.desc(), model.ora.desc()).all(), pending_count
    else:
        return [], pending_count
    return rows.order_by(model.data, model.ora).all(), pending_count
