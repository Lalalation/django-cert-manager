"""生成演示数据，方便本地把接口跑起来。

用法：
    python manage.py seed_demo
    python manage.py seed_demo --skip-stats   # 不立即执行统计任务
"""
import random
from datetime import timedelta

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.core.management.base import BaseCommand
from django.utils import timezone

from certs.models import BusinessLine, Domain, SSLCertificate
from certs.tasks import daily_certificate_stats
from common.crypto import encrypt


def _fake_private_key_pem() -> str:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.TraditionalOpenSSL,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()


class Command(BaseCommand):
    help = "生成方案 B 的演示数据"

    def add_arguments(self, parser):
        parser.add_argument("--skip-stats", action="store_true", help="不立即执行统计任务")

    def handle(self, *args, **options):
        random.seed(42)
        now = timezone.now()

        payment = BusinessLine.objects.get_or_create(name="支付业务线", defaults={"owner": "李四"})[0]
        mall = BusinessLine.objects.get_or_create(name="商城业务线", defaults={"owner": "王五"})[0]

        domain_seed = [
            ("pay.example.com", payment, 5),
            ("api.pay.example.com", payment, 20),
            ("shop.example.com", mall, 60),
            ("static.example.com", mall, 200),
        ]
        for domain_name, business_line, days_left in domain_seed:
            domain, _ = Domain.objects.get_or_create(
                name=domain_name, defaults={"business_line": business_line}
            )
            if not domain.certificates.exists():
                SSLCertificate.objects.create(
                    domain=domain,
                    serial_no=f"{random.randint(10**11, 10**12)}",
                    issuer="CN=Demo CA",
                    subject=f"CN={domain_name}",
                    not_before=now - timedelta(days=300),
                    not_after=now + timedelta(days=days_left),
                    encrypted_private_key=encrypt(_fake_private_key_pem()),
                )

        if not options["skip_stats"]:
            daily_certificate_stats()

        self.stdout.write(self.style.SUCCESS("演示数据生成完成"))
        self.stdout.write("  /api/            查看接口索引")
        self.stdout.write("  /api/domains/    域名列表")
