# -*- coding: utf-8 -*-
"""统一路径配置：相对脚本位置定位项目，支持版本切换。
默认版本 V0-初始，可用环境变量覆盖：TFM_VERSION=V1 python skill_table.py"""
import os
SCRIPTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(SCRIPTS)                       # 项目根
VERSION = os.environ.get('TFM_VERSION', 'V0-初始')
VERDIR = os.path.join(ROOT, VERSION)                  # <版本>/
DATADIR = os.path.join(VERDIR, '_data')               # <版本>/_data/  (生成脚本的输入json)
HERODIR = os.path.join(VERDIR, '英雄分析')             # <版本>/英雄分析/
os.makedirs(HERODIR, exist_ok=True)

def data(name):
    return os.path.join(DATADIR, name)
