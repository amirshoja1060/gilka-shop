from django.core.paginator import Paginator
from django.db.models import F, Min, Prefetch, Q
from django.shortcuts import get_object_or_404, render
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_GET
from django.views.decorators.vary import vary_on_headers
from .selectors import live


def store_filters(request, rows):
    from shop.models import Variant

    options = {}
    for name in ('category', 'grade'):
        field = 'live__' + name
        options[name + '_options'] = rows.exclude(**{field: ''}).order_by(field).values_list(field, flat=True).distinct()
        value = request.GET.get(name, '')[:80]
        if value:
            rows = rows.filter(**{field: value})
        options[name] = value
    match = Q(variants__active=True, variants__stock__gt=0)
    for name, lookup in [('minimum', 'gte'), ('maximum', 'lte')]:
        value = request.GET.get(name, '').strip()
        if value.isdecimal() and len(value) <= 18:
            match &= Q(**{'variants__price__' + lookup: int(value)})
            options[name] = value
    rows = rows.annotate(start_price=Min('variants__price', filter=match))
    if request.GET.get('available') == '1' or 'minimum' in options or 'maximum' in options:
        rows = rows.filter(start_price__isnull=False)
    sort = request.GET.get('sort')
    if sort in ('low', 'high'):
        order = F('start_price').asc(nulls_last=True) if sort == 'low' else F('start_price').desc(nulls_last=True)
        rows = rows.order_by(order, '-pk')
        options['sort'] = sort
    packs = Variant.objects.filter(active=True, stock__gt=0).order_by('price', 'pk')
    if 'minimum' in options:
        packs = packs.filter(price__gte=int(options['minimum']))
    if 'maximum' in options:
        packs = packs.filter(price__lte=int(options['maximum']))
    return rows.prefetch_related(Prefetch('variants', queryset=packs, to_attr='available_packs')), options


@require_GET
@vary_on_headers('HX-Target')
@cache_control(private=True)
def listing(request, model):
    kind = model._meta.app_label
    rows = live(model)
    options = {}
    if kind == 'shop':
        rows, options = store_filters(request, rows)
    q = request.GET.get('q', '').strip()[:100]
    if q:
        search = Q(live__title__icontains=q)
        if kind == 'shop':
            search |= Q(live__grade__icontains=q) | Q(live__category__icontains=q)
        rows = rows.filter(search)
    available = request.GET.get('available') == '1' and kind == 'shop'
    page = Paginator(rows, 12).get_page(request.GET.get('page'))
    partial = request.headers.get('HX-Target') == 'catalog-results'
    if kind == 'shop':
        template = 'shop/results.html' if partial else 'shop/list.html'
    else:
        template = 'catalog/_cards.html' if partial else 'catalog/list.html'
    return render(request, template,
                  {'kind': kind, 'q': q, 'page': page, 'available': available, **options})


@require_GET
@cache_control(private=True)
def detail(request, model, pk):
    entry = get_object_or_404(live(model), pk=pk)
    kind = model._meta.app_label
    return render(request, 'shop/detail.html' if kind == 'shop' else 'catalog/detail.html', {
        'content': entry.live, 'kind': kind,
        'packs': entry.variants.filter(active=True).order_by('price', 'pk') if kind == 'shop' else [],
    })
