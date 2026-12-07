from django.contrib import admin
from django.urls import include, path

handler404 = "core.views.error_404"
handler500 = "core.views.error_500"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("account/", include("accounts.urls")),
    path("", include("core.urls")),
    path("", include("learning.urls")),
    path("tutor/", include("tutor.urls")),
    path("spark/", include("community.urls")),
]
