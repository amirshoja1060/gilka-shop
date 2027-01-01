from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import render

from blog.models import Post
from publishing.models import State
from publishing.selectors import workspace
from publishing.services import check_access, can_access
from shop.models import Product
from .forms import ArticleForm, ProductForm


SECTIONS = {
    'products': (Product, ProductForm, 'محصول'),
    'posts': (Post, ArticleForm, 'مقاله'),
}


def section(request, kind, action):
    if kind not in SECTIONS:
        raise Http404
    spec = SECTIONS[kind]
    check_access(request.user, spec[0], action)
    return spec


def review_queue(user, model):
    return workspace(model).filter(latest__state=State.WAIT).exclude(owner=user)


def screen(request, name, **context):
    if 'rows' in context:
        context['page'] = Paginator(context.pop('rows'), 12).get_page(request.GET.get('page'))
    counts = {}
    for kind, (model, _, _) in SECTIONS.items():
        if can_access(request.user, model, 'review'):
            if context.get('reviewing') and context['kind'] == kind:
                counts[kind] = context['page'].paginator.count
            else:
                counts[kind] = review_queue(request.user, model).count()
    response = render(request, f'dashboard/{name}.html', {'panel': True, 'review_counts': counts, **context})
    response['Cache-Control'] = 'private, no-store'
    return response
