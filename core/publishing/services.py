from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from .models import State


class Conflict(Exception):
    """The requested transition is no longer possible."""


def can_access(actor, model, action):
    opts = model._meta
    return actor.is_active and actor.has_perm(f'{opts.app_label}.{action}_{opts.model_name}')


def check_access(actor, model, action):
    if not can_access(actor, model, action) and not (action == 'submit' and can_access(actor, model, 'review')):
        raise PermissionDenied


def locked(model, pk, expected, **scope):
    entry = get_object_or_404(model.objects.select_for_update(), pk=pk, **scope)
    if entry.archived or not entry.latest_id or str(entry.latest_id) != str(expected):
        raise Conflict
    if entry.latest.entry_id != pk or (entry.live_id and entry.live.entry_id != pk):
        raise Conflict
    return entry


@transaction.atomic
def write(actor, model, action, *, data=None, pk=None, expected=None):
    """Create a new immutable content snapshot. Only workflow metadata changes later."""
    check_access(actor, model, 'submit')
    if action not in ('draft', 'submit', 'remove', 'withdraw'):
        raise Conflict
    if pk is None:
        if action in ('remove', 'withdraw') or expected:
            raise Conflict
        entry = model.objects.create(owner=actor)
    else:
        entry = locked(model, pk, expected, owner=actor)
        current = entry.latest
        if action == 'withdraw':
            if current.state != State.WAIT:
                raise Conflict
            current.state = State.WITHDRAWN
            current.save(update_fields=['state', 'updated'])
            return entry
        if current.state == State.WAIT:
            raise Conflict

    revision = entry.versions.model
    if action == 'remove':
        if not entry.live_id:
            entry.archived = True
            entry.save(update_fields=['archived'])
            return entry
        data = {name: getattr(entry.live, name) for name in revision.content_fields}
    state = State.DRAFT if action == 'draft' else State.WAIT
    version = revision(entry=entry, state=state, removal=action == 'remove',
                       submitted=timezone.now() if state == State.WAIT else None,
                       **{name: data[name] for name in revision.content_fields if name in data})
    version.full_clean(exclude=['reviewer', 'decided', 'submitted'])
    version.save()
    entry.latest = version
    entry.save(update_fields=['latest'])
    if action == 'submit' and can_access(actor, model, 'review'):
        _finish(entry, actor, 'approve', '')
    return entry


@transaction.atomic
def decide(actor, model, pk, version, decision, note=''):
    check_access(actor, model, 'review')
    entry = locked(model, pk, version)
    if entry.owner_id == actor.pk:
        raise PermissionDenied
    current = entry.latest
    note = note.strip()
    if (current.state != State.WAIT or decision not in ('approve', 'reject')
            or (decision == 'reject' and not note) or len(note) > 500):
        raise Conflict
    _finish(entry, actor, decision, note)


def _finish(entry, actor, decision, note):
    current = entry.latest
    current.state = State.YES if decision == 'approve' else State.NO
    current.reviewer, current.decided, current.note = actor, timezone.now(), note
    current.save(update_fields=['state', 'reviewer', 'decided', 'note', 'updated'])
    if decision == 'approve':
        entry.archived = current.removal
        entry.live = None if current.removal else current
        entry.save(update_fields=['live', 'archived'])
        if not current.removal and hasattr(current, 'publish_pack'):
            current.publish_pack()
