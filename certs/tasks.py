"""方案 B 的 Celery 周期任务。"""
import logging
from collections import Counter
from datetime import date, timedelta

from celery import shared_task
from django.utils import timezone

from .models import CertificateStat, SSLCertificate

logger = logging.getLogger(__name__)

RENEW_WINDOW_DAYS = 30
RENEW_COOLDOWN_HOURS = 24


def bucket_of(days_left: int) -> str:
    """按剩余天数分档：<7 / <30 / <90 / 其他；已过期（负数）归入 <7 档。"""
    if days_left < 7:
        return "lt_7"
    if days_left < 30:
        return "lt_30"
    if days_left < 90:
        return "lt_90"
    return "other"


@shared_task
def check_and_renew_certificates() -> int:
    """每 8 小时检查一次 30 天内即将过期的证书并触发续签。

    真实续签依赖 CA 接口，笔试环境用 mock 记录代替，但触发链路完整。
    """
    now = timezone.now()
    deadline = now + timedelta(days=RENEW_WINDOW_DAYS)
    queryset = (
        SSLCertificate.objects.filter(not_after__isnull=False, not_after__lte=deadline)
        .select_related("domain")
        .order_by("not_after")
    )

    triggered = 0
    for certificate in queryset.iterator():
        last_requested = certificate.renew_requested_at
        if last_requested and last_requested >= now - timedelta(hours=RENEW_COOLDOWN_HOURS):
            continue  # 冷却期内不重复触发，避免打爆 CA

        # mock：真实场景调用 ACME/CA 接口提交续签
        logger.info(
            "触发证书续签 domain=%s not_after=%s",
            certificate.domain.name,
            certificate.not_after,
        )
        certificate.renew_requested_at = now
        certificate.save(update_fields=["renew_requested_at"])
        triggered += 1

    logger.info("证书续签检查完成，触发数量=%s", triggered)
    return triggered


@shared_task
def daily_certificate_stats(stat_date: str | None = None) -> int:
    """每天 00:00 按 业务线 × 剩余有效期分档 统计证书数量并写库。"""
    now = timezone.now()
    day = timezone.localdate()
    if stat_date:
        day = date.fromisoformat(stat_date)

    counts = Counter()
    queryset = SSLCertificate.objects.filter(not_after__isnull=False).select_related(
        "domain__business_line"
    )
    for certificate in queryset.iterator():
        business_line_id = certificate.domain.business_line_id
        days_left = (certificate.not_after - now).days
        counts[(business_line_id, bucket_of(days_left))] += 1

    written = 0
    for (business_line_id, bucket), cert_count in counts.items():
        CertificateStat.objects.update_or_create(
            stat_date=day,
            business_line_id=business_line_id,
            bucket=bucket,
            defaults={"cert_count": cert_count},
        )
        written += 1

    logger.info("证书统计完成，日期=%s，写入行数=%s", day, written)
    return written
