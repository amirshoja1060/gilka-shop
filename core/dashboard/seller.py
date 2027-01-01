from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_GET, require_POST, require_http_methods

from publishing.models import State
from publishing.selectors import workspace
from publishing.services import Conflict, can_access, write
from .common import screen, section


@login_required
@require_GET
def listing(request, kind):
    model, _, label = section(request, kind, 'submit')
    rows = workspace(model, request.user)
    return screen(request, 'entries', rows=rows, kind=kind, label=label)


@login_required
@require_http_methods(['GET', 'POST'])
def edit(request, kind, pk=None):
    model, form_class, label = section(request, kind, 'submit')
    direct = can_access(request.user, model, 'review')
    initial = {}
    has_packs = False
    if pk is not None:
        entry = get_object_or_404(workspace(model, request.user), pk=pk)
        if entry.latest.state == State.WAIT:
            messages.error(request, 'درخواست در صف بررسی است. ابتدا آن را پس بگیرید.')
            return redirect('dashboard:mine', kind)
        initial = {key: getattr(entry.latest, key) for key in entry.latest.content_fields}
        initial['expected'] = entry.latest_id
        has_packs = kind == 'products' and entry.variants.exists()
    form = form_class(request.POST if request.method == 'POST' else None, request.FILES or None, initial=initial)
    if has_packs:
        for field in ('pack_label', 'price', 'stock'):
            form.fields[field].disabled = True
            form.fields[field].required = False
    if form.is_valid():
        try:
            action = request.POST.get('action')
            if action not in ('draft', 'submit'):
                raise Conflict
            write(request.user, model, action, data=form.cleaned_data, pk=pk,
                  expected=form.cleaned_data['expected'])
        except (Conflict, ValidationError):
            form.add_error(None, 'نسخه تغییر کرده یا داده‌ها نامعتبرند. متن را کپی و صفحه را تازه کنید.')
        else:
            messages.success(request, 'پیش‌نویس ذخیره شد.' if action == 'draft' else
                             'منتشر شد.' if direct else 'به صف بررسی رفت.')
            return redirect('dashboard:mine', kind)
    return screen(request, 'form', form=form, editing=True, kind=kind, has_packs=has_packs, direct=direct,
                  heading=('ویرایش ' if pk else 'ثبت ') + label)


@login_required
@require_POST
def transition(request, kind, pk):
    model, _, _ = section(request, kind, 'submit')
    try:
        action = request.POST.get('action')
        if action not in ('remove', 'withdraw'):
            raise Conflict
        write(request.user, model, action, pk=pk, expected=request.POST.get('expected'))
    except Conflict:
        messages.error(request, 'عملیات روی این نسخه مجاز نیست. وضعیت فعلی را بررسی کنید.')
    else:
        messages.success(request, 'وضعیت درخواست به‌روز شد.')
    return redirect('dashboard:mine', kind)
