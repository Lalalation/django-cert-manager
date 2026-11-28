"""Django 项目配置包，导入时顺带加载 Celery 应用。"""
from .celery import app as celery_app

__all__ = ("celery_app",)
