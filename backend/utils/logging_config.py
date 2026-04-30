import logging
import sys
import os
from logging.handlers import RotatingFileHandler

def setup_logger(name=__name__):
    """
    إعداد نظام سجلات احترافي يكتب في الكونسول وفي ملف خارجي مع التدوير الآلي
    """
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)

    # التحقق من وجود مجلد السجلات
    if not os.path.exists('logs'):
        os.makedirs('logs')

    # 1. تنسيق السجلات
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # 2. المشغل للكونسول (Console Handler)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # 3. المشغل للملف (Rotating File Handler)
    # الاحتفاظ بـ 5 ملفات كحد أقصى، كل ملف 10 ميجا بايت
    file_handler = RotatingFileHandler(
        'logs/backend.log', 
        maxBytes=10*1024*1024, 
        backupCount=5,
        encoding='utf-8'
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger
