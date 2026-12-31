from django.db.models import F
from .models import State


def live(model):
    # Return only the approved version; never expose latest to public templates.
    return model.objects.filter(archived=False, live__state=State.YES, live__removal=False,
                                live__entry_id=F('pk')).select_related('live').order_by('-live__decided','-pk')


def workspace(model, owner=None):
    rows = model.objects.filter(archived=False, latest__entry_id=F('pk'))
    if owner is not None:
        rows = rows.filter(owner=owner)
    return rows.select_related('latest','live','owner','owner__user_profile').order_by('-latest__updated', '-pk')
