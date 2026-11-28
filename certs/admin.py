from django.contrib import admin

from .models import BusinessLine, CertificateStat, Domain, SSLCertificate


@admin.register(BusinessLine)
class BusinessLineAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "owner", "created_at"]


@admin.register(Domain)
class DomainAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "business_line", "port", "created_at"]
    list_filter = ["business_line"]
    search_fields = ["name"]


@admin.register(SSLCertificate)
class SSLCertificateAdmin(admin.ModelAdmin):
    list_display = ["id", "domain", "issuer", "not_after", "last_checked_at", "renew_requested_at"]
    list_filter = ["issuer"]
    exclude = ["encrypted_private_key"]


@admin.register(CertificateStat)
class CertificateStatAdmin(admin.ModelAdmin):
    list_display = ["id", "stat_date", "business_line", "bucket", "cert_count"]
    list_filter = ["stat_date", "bucket"]
