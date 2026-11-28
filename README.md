# 域名与 SSL 证书管理系统（Django 笔试题 · 方案 B）

用 Django + Celery 实现企业域名与证书管理的笔试题：多表模型、CRUD、HTTPS 证书有效性检测、私钥加密存储、到期续签检查、每日分档统计、请求耗时中间件。

## 功能对照

| 题目要求 | 实现位置 |
| --- | --- |
| 域名 / SSL 证书 / 业务线 多表模型 | `certs/models.py` |
| 模型增删改查接口 | `certs/views.py`、`certs/urls.py` |
| 主动检测域名 HTTPS 证书是否有效 | `certs/probes.py`、`/api/domains/{id}/check-cert/` |
| 每 8 小时检查并为 30 天内到期证书触发续签，私钥加密落库 | `certs/tasks.py::check_and_renew_certificates` |
| 每天 00:00 按业务线 × 剩余有效期分档统计 | `certs/tasks.py::daily_certificate_stats` |
| 统计请求耗时的中间件 | `common/middleware.py` |

## 技术栈

Python 3.12 / Django 5.2 / DRF / Celery 5 + Redis / cryptography（x509 + Fernet）/ SQLite

## 快速开始

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
# 把输出填入 .env 的 FIELD_ENCRYPTION_KEY

python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

打开 <http://127.0.0.1:8000/api/> 查看接口索引。

启动 Celery（需要 Redis）：

```bash
celery -A config worker -l info
celery -A config beat -l info
```

## 接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET/POST | `/api/business-lines/` | 业务线 |
| GET/PUT/PATCH/DELETE | `/api/business-lines/{id}/` | 业务线详情 |
| GET/POST | `/api/domains/` | 域名（支持 `?business_line=`） |
| GET/PUT/PATCH/DELETE | `/api/domains/{id}/` | 域名详情 |
| GET/POST | `/api/domains/{id}/check-cert/` | 检测 HTTPS 证书是否有效 |
| GET/POST | `/api/certificates/` | 证书（`private_key` 仅写入） |
| GET/PUT/PATCH/DELETE | `/api/certificates/{id}/` | 证书详情 |
| GET | `/api/certificate-stats/` | 分档统计查询 |

```bash
curl http://127.0.0.1:8000/api/domains/1/check-cert/
```

返回示例（真实检测 `www.python.org`）：

```json
{
  "target": "www.python.org:443",
  "valid": true,
  "chain_verified": true,
  "not_after": "2027-02-14T13:03:45+00:00",
  "days_left": 78,
  "issuer": "CN=GlobalSign Atlas R3 DV TLS CA 2025 Q4,O=GlobalSign nv-sa,C=BE",
  "error": null
}
```

## 设计要点

### 证书检测（本题最关键）

默认的 `ssl.create_default_context()` 遇到**已过期 / 自签 / 链不完整**会直接在握手阶段抛 `SSLCertVerificationError`，拿不到 `notAfter`。实现分两步：

1. 先按标准校验握手，成功则 `chain_verified=True`；
2. 失败后用 `CERT_NONE` 重新连接（仅用于读取证书内容，不代表可信），解析 DER 得到有效期。

必须传 `server_hostname`（SNI），否则多域名服务器会返回默认证书。整个过程 `timeout=5`，失败按 timeout / dns / refused / handshake 分类返回，不抛 500。

### 分档规则

`<7 天` / `7–30 天` / `30–90 天` / `≥90 天`，已过期为负数归入 `<7 天` 档。

### 私钥安全

私钥 Fernet 加密后存 `encrypted_private_key`，序列化器 `private_key` 为 `write_only`，响应只返回 `has_private_key`；Admin 也 `exclude` 该字段。

### 续签节流

`renew_requested_at` 做 24 小时冷却，避免 8 小时一次的任务把 CA 打爆。真实续签依赖 CA 接口，代码中用 mock 记录代替并注明。

### 统计幂等

`CertificateStat` 唯一约束 `(stat_date, business_line, bucket)`，任务用 `update_or_create`，重跑不产生重复行。

## 测试

```bash
python manage.py test
```

覆盖分档边界、续签 24 小时冷却、统计幂等、加解密往返。

## 推送到 GitHub

```bash
git remote add origin https://github.com/<你的用户名>/<仓库名>.git
git branch -M main
git push -u origin main
```
