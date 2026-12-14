"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('', include('apps.accounts.urls')),
    path('', include('apps.dashboard.urls')),
    path('empresas/', include('apps.companies.urls')),
    path('clientes/', include('apps.customers.urls')),
    path('produtos/', include('apps.products.urls')),
    path('projetos/', include('apps.projects.urls')),
    path('propostas/', include('apps.proposals.urls')),
    path('servicos/', include('apps.services.urls')),
    path('tarefas/', include('apps.tasks.urls')),
    path('configuracoes/', include('apps.configurations.urls')),
    path('integracoes/', include('apps.integrations.urls')),
    path('whatsapp/', include('apps.whatsapp.urls')),
    path('mapa/', include('apps.maps.urls')),
    path('', include('apps.opportunities.urls')),
    path('admin/', admin.site.urls),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
