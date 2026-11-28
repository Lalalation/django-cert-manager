from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from .models import BusinessLine, CertificateStat, Domain, SSLCertificate
from .tasks import bucket_of, check_and_renew_certificates, daily_certificate_stats


class BucketTest(TestCase):
    def test_bucket_boundaries(self):
        self.assertEqual(bucket_of(-5), "lt_7")  # 已过期归入 <7 天档
        self.assertEqual(bucket_of(0), "lt_7")
        self.assertEqual(bucket_of(6), "lt_7")
        self.assertEqual(bucket_of(7), "lt_30")
        self.assertEqual(bucket_of(29), "lt_30")
        self.assertEqual(bucket_of(30), "lt_90")
        self.assertEqual(bucket_of(89), "lt_90")
        self.assertEqual(bucket_of(90), "other")
        self.assertEqual(bucket_of(365), "other")


class CertificateTaskTest(TestCase):
    def setUp(self):
        self.business_line = BusinessLine.objects.create(name="交易业务线", owner="张三")
        self.domain = Domain.objects.create(name="example.com", business_line=self.business_line)
        self.certificate = SSLCertificate.objects.create(
            domain=self.domain,
            not_after=timezone.now() + timedelta(days=10),
        )

    def test_renew_is_not_triggered_twice_within_cooldown(self):
        self.assertEqual(check_and_renew_certificates(), 1)
        self.assertEqual(check_and_renew_certificates(), 0)

    def test_daily_stats_is_idempotent(self):
        daily_certificate_stats(stat_date="2026-01-01")
        daily_certificate_stats(stat_date="2026-01-01")
        stats = CertificateStat.objects.filter(stat_date="2026-01-01")
        self.assertEqual(stats.count(), 1)
        self.assertEqual(stats.first().bucket, "lt_30")
        self.assertEqual(stats.first().cert_count, 1)
