from django.utils import timezone
from rest_framework import serializers

from common.crypto import encrypt

from .models import BusinessLine, CertificateStat, Domain, SSLCertificate


class BusinessLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = BusinessLine
        fields = ["id", "name", "owner", "created_at"]


class DomainSerializer(serializers.ModelSerializer):
    business_line_name = serializers.CharField(source="business_line.name", read_only=True)
    certificate_count = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Domain
        fields = [
            "id",
            "name",
            "business_line",
            "business_line_name",
            "port",
            "certificate_count",
            "created_at",
        ]

    def get_certificate_count(self, obj):
        return getattr(obj, "certificate_count", None) or obj.certificates.count()


class SSLCertificateSerializer(serializers.ModelSerializer):
    # 私钥只进不出
    private_key = serializers.CharField(
        write_only=True, required=False, allow_blank=True, max_length=20000
    )
    has_private_key = serializers.SerializerMethodField(read_only=True)
    days_left = serializers.SerializerMethodField(read_only=True)
    domain_name = serializers.CharField(source="domain.name", read_only=True)

    class Meta:
        model = SSLCertificate
        fields = [
            "id",
            "domain",
            "domain_name",
            "serial_no",
            "issuer",
            "subject",
            "not_before",
            "not_after",
            "private_key",
            "has_private_key",
            "days_left",
            "last_checked_at",
            "renew_requested_at",
            "created_at",
        ]
        read_only_fields = ["last_checked_at", "renew_requested_at", "created_at"]

    def get_has_private_key(self, obj):
        return bool(obj.encrypted_private_key)

    def get_days_left(self, obj):
        if not obj.not_after:
            return None
        return (obj.not_after - timezone.now()).days

    def create(self, validated_data):
        private_key = validated_data.pop("private_key", "")
        certificate = SSLCertificate(**validated_data)
        if private_key:
            certificate.encrypted_private_key = encrypt(private_key)
        certificate.save()
        return certificate

    def update(self, instance, validated_data):
        private_key = validated_data.pop("private_key", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        if private_key:
            instance.encrypted_private_key = encrypt(private_key)
        instance.save()
        return instance


class CertificateStatSerializer(serializers.ModelSerializer):
    business_line_name = serializers.CharField(source="business_line.name", read_only=True)
    bucket_display = serializers.CharField(source="get_bucket_display", read_only=True)

    class Meta:
        model = CertificateStat
        fields = [
            "id",
            "stat_date",
            "business_line",
            "business_line_name",
            "bucket",
            "bucket_display",
            "cert_count",
        ]
