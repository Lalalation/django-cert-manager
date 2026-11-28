from datetime import timedelta

from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import BusinessLine, CertificateStat, Domain, SSLCertificate
from .probes import probe_certificate
from .serializers import (
    BusinessLineSerializer,
    CertificateStatSerializer,
    DomainSerializer,
    SSLCertificateSerializer,
)


class BusinessLineViewSet(viewsets.ModelViewSet):
    queryset = BusinessLine.objects.all()
    serializer_class = BusinessLineSerializer


class DomainViewSet(viewsets.ModelViewSet):
    serializer_class = DomainSerializer

    def get_queryset(self):
        queryset = Domain.objects.select_related("business_line").all()
        business_line = self.request.query_params.get("business_line")
        keyword = self.request.query_params.get("keyword")
        if business_line:
            queryset = queryset.filter(business_line_id=business_line)
        if keyword:
            queryset = queryset.filter(name__icontains=keyword)
        return queryset

    @action(detail=True, methods=["get", "post"], url_path="check-cert")
    def check_cert(self, request, pk=None):
        """主动检测该域名当前 HTTPS 证书是否有效（可访问且未过期）。"""
        domain = self.get_object()
        try:
            timeout = float(request.query_params.get("timeout", 5))
        except (TypeError, ValueError):
            timeout = 5.0
        timeout = min(max(timeout, 0.5), 15.0)

        result = probe_certificate(domain.name, domain.port, timeout=timeout)
        result["domain_id"] = domain.id

        # 顺带刷新最近一张证书的检测时间与有效期，便于列表页展示
        latest = domain.certificates.order_by("-created_at").first()
        if latest is not None:
            latest.last_checked_at = timezone.now()
            if result.get("not_after"):
                latest.not_after = result["not_after"]
                latest.issuer = result.get("issuer") or latest.issuer
            latest.save(update_fields=["last_checked_at", "not_after", "issuer"])

        return Response(result)


class SSLCertificateViewSet(viewsets.ModelViewSet):
    serializer_class = SSLCertificateSerializer

    def get_queryset(self):
        queryset = SSLCertificate.objects.select_related("domain").all()
        domain = self.request.query_params.get("domain")
        if domain:
            queryset = queryset.filter(domain_id=domain)

        expiring_days = self.request.query_params.get("expiring_within_days")
        if expiring_days:
            try:
                deadline = timezone.now() + timedelta(days=int(expiring_days))
            except (TypeError, ValueError):
                deadline = None
            if deadline:
                queryset = queryset.filter(not_after__lte=deadline)
        return queryset


class CertificateStatViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CertificateStatSerializer

    def get_queryset(self):
        queryset = CertificateStat.objects.select_related("business_line").all()
        stat_date = self.request.query_params.get("stat_date")
        business_line = self.request.query_params.get("business_line")
        if stat_date:
            queryset = queryset.filter(stat_date=stat_date)
        if business_line:
            queryset = queryset.filter(business_line_id=business_line)
        return queryset
