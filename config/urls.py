"""项目路由：接口统一挂在 /api/ 下。"""
from django.contrib import admin
from django.urls import include, path

from common.views import api_index, health

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", api_index, name="api-index"),
    path("api/health/", health, name="health"),
    path("api/", include("certs.urls")),
]
