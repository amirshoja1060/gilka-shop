from django.shortcuts import render
from django.views.generic import TemplateView


# Create your views here.

class IndexView(TemplateView):
    template_name = 'website/index.html'

class ContactView(TemplateView):
    template_name = 'website/contact.html'

class AboutView(TemplateView):
    template_name = 'website/about.html'


class TestView(TemplateView):
    template_name = 'website/test_htmx.html'
