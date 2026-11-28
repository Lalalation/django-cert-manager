from rest_framework.routers import DefaultRouter

from .views import (
    BusinessLineViewSet,
    CertificateStatViewSet,
    DomainViewSet,
    SSLCertificateViewSet,
)

router = DefaultRouter()
router.register("business-lines", BusinessLineViewSet, basename="business-line")
router.register("domains", DomainViewSet, basename="domain")
router.register("certificates", SSLCertificateViewSet, basename="certificate")
router.register("certificate-stats", CertificateStatViewSet, basename="certificate-stat")

urlpatterns = router.urls
