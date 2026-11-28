"""公共视图：接口索引与健康检查。"""
from django.http import JsonResponse


def api_index(request):
    return JsonResponse(
        {
            "project": "域名与 SSL 证书管理系统（Django 笔试题方案 B）",
            "business_lines": "/api/business-lines/",
            "domains": "/api/domains/",
            "certificates": "/api/certificates/",
            "域名证书检测": "/api/domains/{id}/check-cert/",
            "统计查询": "/api/certificate-stats/",
        }
    )


def health(request):
    return JsonResponse({"status": "ok"})
