"""方案 B：域名与 SSL 证书管理系统的数据模型。

层级关系：BusinessLine 1—N Domain 1—N SSLCertificate（保留换证历史）
"""
from django.db import models


class BusinessLine(models.Model):
    name = models.CharField("业务线名称", max_length=64, unique=True)
    owner = models.CharField("负责人", max_length=64, blank=True, default="")
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        verbose_name = "业务线"
        verbose_name_plural = "业务线"
        ordering = ["id"]

    def __str__(self):
        return self.name


class Domain(models.Model):
    name = models.CharField("域名", max_length=255, unique=True)
    business_line = models.ForeignKey(
        BusinessLine, on_delete=models.PROTECT, related_name="domains", verbose_name="所属业务线"
    )
    port = models.PositiveIntegerField("HTTPS 端口", default=443)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        verbose_name = "域名"
        verbose_name_plural = "域名"
        ordering = ["id"]
        indexes = [models.Index(fields=["business_line"])]

    def __str__(self):
        return self.name


class SSLCertificate(models.Model):
    domain = models.ForeignKey(
        Domain, on_delete=models.CASCADE, related_name="certificates", verbose_name="所属域名"
    )
    serial_no = models.CharField("证书序列号", max_length=128, blank=True, default="")
    issuer = models.CharField("签发机构", max_length=255, blank=True, default="")
    subject = models.CharField("证书主题", max_length=255, blank=True, default="")
    not_before = models.DateTimeField("生效时间", null=True, blank=True)
    not_after = models.DateTimeField("过期时间", null=True, blank=True)
    # 只存密文，任何接口与日志都不得输出
    encrypted_private_key = models.TextField("加密后的私钥", blank=True, default="")
    last_checked_at = models.DateTimeField("最近检测时间", null=True, blank=True)
    renew_requested_at = models.DateTimeField("最近触发续签时间", null=True, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        verbose_name = "SSL 证书"
        verbose_name_plural = "SSL 证书"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["not_after"]), models.Index(fields=["domain"])]

    def __str__(self):
        return f"{self.domain.name} not_after={self.not_after}"


class CertificateStat(models.Model):
    """每天 00:00 按 业务线 × 剩余有效期分档 落库的证书数量。"""

    BUCKET_CHOICES = [
        ("lt_7", "<7天"),
        ("lt_30", "7-30天"),
        ("lt_90", "30-90天"),
        ("other", "≥90天"),
    ]

    stat_date = models.DateField("统计日期")
    business_line = models.ForeignKey(
        BusinessLine, on_delete=models.CASCADE, related_name="cert_stats", verbose_name="业务线"
    )
    bucket = models.CharField("剩余有效期分档", max_length=8, choices=BUCKET_CHOICES)
    cert_count = models.PositiveIntegerField("证书数量", default=0)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        verbose_name = "证书数量统计"
        verbose_name_plural = "证书数量统计"
        ordering = ["-stat_date", "business_line_id", "bucket"]
        unique_together = [("stat_date", "business_line", "bucket")]

    def __str__(self):
        return f"{self.stat_date} {self.business_line} {self.bucket}={self.cert_count}"
