#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
中国国企/央企及陕西省市县全量央国企官网招聘直连 + 全网口碑评价聚合系统
(手机端直连抓取 + 官媒/民间/员工多维评价库 + Kivy Android APK 完整版)

核心特性：
1. 陕西省属 + 各地市属（西安/宝鸡/榆林/延安/咸阳/渭南/汉中/安康等） + 驻陕央企 + 全国核心央企官网直连矩阵。
2. 全网多维企业评价与薪酬口碑智库（官媒评级 + 官方薪酬披露 + 民间/员工真实口碑）：
   - 整合 2026 中国企业 500 强权威营收排名、陕西省国资委经营业绩考核 A 级通报、企业年度工资总额披露；
   - 整合各求职社区、高校就业网、校友与在职员工关于薪酬待遇（如七险二金、年均工资、本硕年薪区间）、
     工作强度（总部研究院 vs 一线驻场/矿区/施工）、免笔试直通政策及晋升通道的真实评价；
   - 支持在手机端点击【联网深搜全网评价】实时抓取目标企业的最新媒体报道与民间讨论，并支持本地添加个人面评/打听笔记。
3. 手机端高并发直连抓取：每次打开/登录 App 自动启动后台线程池并发请求各企业官网，解析最新公告，
   自动去重后写入手机本地 SQLite 数据库，严格按发布时间倒序排列（最新优先）。
4. 招聘公告与企业口碑自动联动：查看任意招聘公告详情时，底部自动挂载该企业的【官媒评价 / 薪酬福利 / 员工口碑】档案，
   并支持一键切换至【企业口碑库】专区按待遇、标签或企业名检索对比。
"""

import concurrent.futures
import json
import os
import re
import sqlite3
import threading
import urllib3
import webbrowser
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from urllib.parse import quote, urljoin

import requests
from bs4 import BeautifulSoup

# 忽略部分国企官网自签名或旧版 SSL 证书告警，确保手机端直连稳定
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


# ==============================================================================
# 1. 内置陕西省属/地市属（西安/宝鸡/榆林/延安等）/驻陕央企 + 全国央企官网直连名录
# ==============================================================================

DEFAULT_OFFICIAL_SOE_SITES: List[Dict[str, str]] = [
    # --- 一、陕西省国资委官方招聘主平台 ---
    {
        "company": "陕西省国资委人才招聘平台(长安卓引)",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://www.changanjoin.com/",
    },
    {
        "company": "陕西省国资委省属企业联合招聘官网",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "http://campus.51job.com/sxgzw/",
    },

    # --- 二、陕西省属大型国有企业官网直连矩阵 ---
    {
        "company": "陕西延长石油（集团）有限责任公司",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://www.sxycpc.com/rlzy/rcln.htm",
    },
    {
        "company": "陕西延长石油集团官方招聘报名系统",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "http://talentsxycpc.com:8088/#/",
    },
    {
        "company": "陕西煤业化工集团有限责任公司(陕煤集团)",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://webhr.shccig.com/webhrN2-zp/home",
    },
    {
        "company": "陕西建工控股集团有限公司(陕建集团)",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://www.sxjgkg.com/",
    },
    {
        "company": "陕西投资集团有限公司(陕投集团)",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://sxigc.zhaopin.com/jobs/index.html",
    },
    {
        "company": "陕西交通控股集团有限公司(陕西交控)",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://www.sxijk.com/",
    },
    {
        "company": "陕西有色金属控股集团有限责任公司",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://www.yousergroup.com/",
    },
    {
        "company": "陕西汽车控股集团有限公司(陕汽控股)",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://www.sxqc.com/join/jobnews-detail-158142.htm",
    },
    {
        "company": "西部机场集团有限公司",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://www.westaport.com/",
    },
    {
        "company": "长安汇通集团有限责任公司",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://www.ca-ht.com/",
    },
    {
        "company": "陕西轨道交通集团有限公司",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://shxgdjt.com/",
    },
    {
        "company": "陕西水务发展集团有限公司",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://www.sxswfzjt.com/",
    },
    {
        "company": "陕西农业发展集团有限公司(陕西农发)",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://www.shaanxinongfa.cn/",
    },
    {
        "company": "陕西旅游集团有限公司(陕旅集团)",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://www.sxtourgroup.com/rlzy/rcdx/tr_3144.htm",
    },
    {
        "company": "陕西文化产业投资控股（集团）有限公司(陕文投)",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://www.shanwentou.com.cn/",
    },
    {
        "company": "陕西电子信息集团有限公司",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://www.sxdzjt.com/",
    },
    {
        "company": "陕西医药控股集团有限责任公司(陕药集团)",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "http://www.sxyyjt.com/",
    },
    {
        "company": "陕西环保产业集团有限责任公司(陕西环保集团)",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "http://www.sxhbjt.com/",
    },
    {
        "company": "陕西地矿集团有限公司",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://www.sndk.cn/",
    },
    {
        "company": "中陕核工业集团有限公司",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "http://www.zshgy.com/",
    },
    {
        "company": "陕西法士特汽车传动集团有限责任公司",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://chinafastgear.com/default/view/2023103110FL3p7.html",
    },
    {
        "company": "秦川机床工具集团股份公司",
        "source_type": "企业官网",
        "region": "陕西宝鸡",
        "url": "http://www.qinchuan.com/",
    },
    {
        "company": "陕西金融控股集团有限公司(陕西金控)",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://www.sxjkgroup.com/",
    },
    {
        "company": "陕西省国际信托股份有限公司(陕国投)",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://www.siti.com.cn/",
    },
    {
        "company": "长安银行股份有限公司",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://www.ccabchina.com/cpyc/zpgg/zpgg.htm",
    },
    {
        "company": "陕西秦农农村商业银行股份有限公司(秦农银行)",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://www.qinnongbank.com/",
    },
    {
        "company": "陕西林业集团有限公司",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "http://www.sxlyjt.com/",
    },
    {
        "company": "陕西粮农集团有限责任公司",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "http://www.sxlng.com/",
    },
    {
        "company": "陕西果业集团有限公司",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "http://www.sxgyjt.com/",
    },
    {
        "company": "陕西省引汉济渭工程建设有限公司",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "http://www.yhjwater.com/",
    },
    {
        "company": "陕西省水电开发集团股份有限公司",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "http://www.sxhpower.com/",
    },

    # --- 三、西安市属国有企业官网矩阵 ---
    {
        "company": "西安城市基础设施建设投资集团(西安城投)",
        "source_type": "企业官网",
        "region": "陕西西安",
        "url": "https://topic.xiancity.cn/cms_udf/2023/chengt/index.shtml",
    },
    {
        "company": "西安工业投资集团有限公司",
        "source_type": "企业官网",
        "region": "陕西西安",
        "url": "https://xagytzjt.com/",
    },
    {
        "company": "陕西鼓风机（集团）有限公司(陕鼓集团)",
        "source_type": "企业官网",
        "region": "陕西西安",
        "url": "http://www.shaangu-group.com/job/ren-cai-zhao-pin.htm",
    },
    {
        "company": "西安水务（集团）有限责任公司",
        "source_type": "企业官网",
        "region": "陕西西安",
        "url": "http://www.xashuiwu.com/",
    },
    {
        "company": "西安银行股份有限公司",
        "source_type": "企业官网",
        "region": "陕西西安",
        "url": "https://www.xacbank.com/",
    },
    {
        "company": "西安高科集团有限公司",
        "source_type": "企业官网",
        "region": "陕西西安",
        "url": "http://www.xagaoke.com/",
    },
    {
        "company": "西安曲江文化产业投资（集团）有限公司",
        "source_type": "企业官网",
        "region": "陕西西安",
        "url": "http://www.qujiang.com.cn/",
    },
    {
        "company": "西安交通投资集团有限公司",
        "source_type": "企业官网",
        "region": "陕西西安",
        "url": "http://www.xajttz.com/",
    },

    # --- 四、宝鸡市属及驻宝鸡重点国有企业官网矩阵 ---
    {
        "company": "宝钛集团有限公司(宝鸡官网)",
        "source_type": "企业官网",
        "region": "陕西宝鸡",
        "url": "http://www.baotigroup.com/",
    },
    {
        "company": "宝钛集团有限公司(国聘官方招聘主页)",
        "source_type": "企业官网",
        "region": "陕西宝鸡",
        "url": "https://www.iguopin.com/company?id=10685394538029429",
    },
    {
        "company": "宝鸡机床集团有限公司",
        "source_type": "企业官网",
        "region": "陕西宝鸡",
        "url": "https://www.bjmtw.com/",
    },
    {
        "company": "陕西西凤酒股份有限公司(西凤集团)",
        "source_type": "企业官网",
        "region": "陕西宝鸡",
        "url": "https://www.sxxfj.com/",
    },
    {
        "company": "宝鸡市投资（集团）有限公司",
        "source_type": "企业官网",
        "region": "陕西宝鸡",
        "url": "http://www.bjsig.com/",
    },
    {
        "company": "宝鸡市城市建设投资开发有限公司(宝鸡城投)",
        "source_type": "企业官网",
        "region": "陕西宝鸡",
        "url": "http://www.bjctgs.com/",
    },
    {
        "company": "陕西宝光集团有限公司(西电宝鸡电气)",
        "source_type": "企业官网",
        "region": "陕西宝鸡",
        "url": "http://www.baoguang.com.cn/",
    },

    # --- 五、榆林市属及驻榆林/神木重点国有企业官网矩阵 ---
    {
        "company": "陕西榆林能源集团有限公司(榆能集团官网)",
        "source_type": "企业官网",
        "region": "陕西榆林",
        "url": "https://www.sxylny.com/html/xxgk/",
    },
    {
        "company": "陕西榆林能源集团有限公司网上报名系统",
        "source_type": "企业官网",
        "region": "陕西榆林",
        "url": "http://ylny.pzhl.net/",
    },
    {
        "company": "榆林市城市投资经营集团有限公司(榆林城投)",
        "source_type": "企业官网",
        "region": "陕西榆林",
        "url": "https://www.sxylct.com/",
    },
    {
        "company": "榆林市财金投资管理集团/榆林市国有资本运营公司",
        "source_type": "企业官网",
        "region": "陕西榆林",
        "url": "https://m.liepin.com/company/9689148/",
    },
    {
        "company": "神木市国有资本投资运营集团有限公司",
        "source_type": "企业官网",
        "region": "陕西榆林神木",
        "url": "https://m.zhaopin.com/company/9161E1YY5IZQ94OK7A.htm",
    },

    # --- 六、延安市属及驻延安重点国有企业官网矩阵 ---
    {
        "company": "延安能源化工（集团）有限责任公司/延安圣地蓝热电",
        "source_type": "企业官网",
        "region": "陕西延安",
        "url": "https://www.iguopin.com/company?id=116746744540175115",
    },
    {
        "company": "延安旅游（集团）有限公司(延旅集团)",
        "source_type": "企业官网",
        "region": "陕西延安",
        "url": "https://m.liepin.com/company/12556907/",
    },
    {
        "company": "陕西延长石油延安能源化工有限责任公司",
        "source_type": "企业官网",
        "region": "陕西延安",
        "url": "https://www.sxycpc.com/rlzy/rcln.htm",
    },

    # --- 七、咸阳、渭南、汉中、安康等陕西其他地市属国企官网矩阵 ---
    {
        "company": "咸阳市国有资本投资/咸阳城发/产投/农投公开选聘平台",
        "source_type": "企业官网",
        "region": "陕西咸阳",
        "url": "http://ideal.51job.com/xygyzb/",
    },
    {
        "company": "陕西兴化集团有限责任公司(咸阳兴平)",
        "source_type": "企业官网",
        "region": "陕西咸阳",
        "url": "http://www.snxhchem.com/",
    },
    {
        "company": "渭南市城市投资集团有限责任公司(渭南城投)",
        "source_type": "企业官网",
        "region": "陕西渭南",
        "url": "https://m.zhipin.com/companys/ddaf3d9bf29cf7b81H192Ny5GVQ~.html",
    },
    {
        "company": "汉中市投资控股集团有限公司(汉中投控)",
        "source_type": "企业官网",
        "region": "陕西汉中",
        "url": "https://m.zhaopin.com/company/CZ531660280.htm",
    },
    {
        "company": "安康市发展投资集团有限公司(安康发投)",
        "source_type": "企业官网",
        "region": "陕西安康",
        "url": "http://www.akftjt.com/",
    },

    # --- 八、驻陕央企总部及央企驻陕核心二级集团/科研院所 ---
    {
        "company": "中国西电集团有限公司(驻陕央企总部)",
        "source_type": "企业官网",
        "region": "陕西西安",
        "url": "https://campus.51job.com/zgxdjt/job.html",
    },
    {
        "company": "中铁一局集团有限公司(驻陕央企)",
        "source_type": "企业官网",
        "region": "陕西西安",
        "url": "http://www.crfeb.com.cn/",
    },
    {
        "company": "中铁二十局集团有限公司(驻陕央企)",
        "source_type": "企业官网",
        "region": "陕西西安",
        "url": "https://www.crcc.cn/col/col1643/index.html",
    },
    {
        "company": "中交第二公路工程局有限公司(中交二公局)",
        "source_type": "企业官网",
        "region": "陕西西安",
        "url": "http://www.shbcccc.com/",
    },
    {
        "company": "中国建筑西北设计研究院有限公司(中建西北院)",
        "source_type": "企业官网",
        "region": "陕西西安",
        "url": "https://nwin.cscec.com/",
    },
    {
        "company": "中国电建集团西北勘测设计研究院(电建西北院)",
        "source_type": "企业官网",
        "region": "陕西西安",
        "url": "https://www.nwh.cn/col/col10460/index.html",
    },
    {
        "company": "中国能建西北电力设计院有限公司",
        "source_type": "企业官网",
        "region": "陕西西安",
        "url": "http://www.nwepdi.com/",
    },
    {
        "company": "国网陕西省电力有限公司",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://zhaopin.sgcc.com.cn/unitPart.html",
    },
    {
        "company": "中国铁路西安局集团有限公司",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://rczp.china-railway.com.cn/page/platform/company_info_list.html",
    },
    {
        "company": "中国石油长庆油田分公司/驻陕单位",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "https://zhaopin.cnpc.com.cn/web/recruitInfo/list",
    },
    {
        "company": "陕西中烟工业有限责任公司/陕西省烟草专卖局",
        "source_type": "企业官网",
        "region": "陕西",
        "url": "http://www.tobacco.gov.cn/gjyc/zpxx/list.shtml",
    },
    {
        "company": "中国航天科技集团第六研究院/第四研究院(驻陕航天)",
        "source_type": "企业官网",
        "region": "陕西西安",
        "url": "https://spacetalent.com.cn/",
    },
    {
        "company": "中航西安飞机工业集团股份有限公司(航空工业西飞)",
        "source_type": "企业官网",
        "region": "陕西西安",
        "url": "https://www.avic.com/",
    },
    {
        "company": "中核西北建设集团有限公司/中核驻陕单位",
        "source_type": "企业官网",
        "region": "陕西西安",
        "url": "https://cnnc.iguopin.com/",
    },
    {
        "company": "中煤陕西能源化工集团有限公司",
        "source_type": "企业官网",
        "region": "陕西榆林",
        "url": "https://www.chinacoal.com/",
    },

    # --- 九、全国通用央企总部官方招聘门户 ---
    {
        "company": "国家电网有限公司",
        "source_type": "企业官网",
        "region": "全国",
        "url": "https://zhaopin.sgcc.com.cn/unitPart.html",
    },
    {
        "company": "中国国家铁路集团有限公司",
        "source_type": "企业官网",
        "region": "全国",
        "url": "https://rczp.china-railway.com.cn/page/platform/company_info_list.html",
    },
    {
        "company": "中国烟草总公司",
        "source_type": "企业官网",
        "region": "全国",
        "url": "http://www.tobacco.gov.cn/gjyc/zpxx/list.shtml",
    },
    {
        "company": "中国石油天然气集团有限公司",
        "source_type": "企业官网",
        "region": "全国",
        "url": "https://zhaopin.cnpc.com.cn/web/recruitInfo/list",
    },
    {
        "company": "中国石油化工集团有限公司",
        "source_type": "企业官网",
        "region": "全国",
        "url": "http://job.sinopec.com/",
    },
    {
        "company": "国家能源投资集团有限责任公司",
        "source_type": "企业官网",
        "region": "全国",
        "url": "http://zhaopin.chnenergy.com.cn/",
    },
    {
        "company": "中国移动通信集团有限公司",
        "source_type": "企业官网",
        "region": "全国",
        "url": "https://job.10086.cn/",
    },
    {
        "company": "中国电信集团有限公司",
        "source_type": "企业官网",
        "region": "全国",
        "url": "https://job.chinatelecom.com.cn/",
    },
    {
        "company": "中国联合网络通信集团有限公司",
        "source_type": "企业官网",
        "region": "全国",
        "url": "https://hr.chinaunicom.com.cn/",
    },
    {
        "company": "中国建筑集团有限公司",
        "source_type": "企业官网",
        "region": "全国",
        "url": "https://job.cscec.com/",
    },
    {
        "company": "中国中车集团有限公司",
        "source_type": "企业官网",
        "region": "全国",
        "url": "https://rczp.crrcgc.cc/",
    },
    {
        "company": "中国银行股份有限公司",
        "source_type": "企业官网",
        "region": "全国",
        "url": "https://www.boc.cn/aboutboc/bi4/",
    },
    {
        "company": "中国工商银行股份有限公司",
        "source_type": "企业官网",
        "region": "全国",
        "url": "https://job.icbc.com.cn/",
    },
    {
        "company": "中国建设银行股份有限公司",
        "source_type": "企业官网",
        "region": "全国",
        "url": "http://job.ccb.com/",
    },
    {
        "company": "中国农业银行股份有限公司",
        "source_type": "企业官网",
        "region": "全国",
        "url": "https://career.abchina.com.cn/",
    },
]


# ==============================================================================
# 2. 内置央国企多维评价库（官媒权威报道 + 官方薪酬福利披露 + 民间/员工真实口碑）
# ==============================================================================

DEFAULT_ENTERPRISE_REVIEWS: List[Dict[str, str]] = [
    {
        "company_key": "陕煤",
        "company_name": "陕西煤业化工集团有限责任公司(陕煤集团)",
        "region": "陕西西安/陕北",
        "tags": "世界500强 | 2026中企500强第59位 | 营收4351亿 | 省属国企T0 | 五险两金",
        "official_media_review": (
            "【陕西发布/中国企联官媒通报】入选2026中国企业500强第59位（居陕西上榜企业第一），"
            "年营业收入4351.30亿元；连续多年入围世界500强，省国资委经营业绩考核常年A级标杆。"
        ),
        "salary_and_benefits": (
            "【官方招聘简章披露】提供行业与地区高竞争力薪酬，足额缴纳五险、住房公积金、企业年金及补充医疗保险（五险两金），"
            "享带薪年休假、津补贴、健康体检、员工餐厅、员工公寓及节日福利。"
        ),
        "folk_and_employee_review": (
            "【民间与员工口碑】公认陕西省属国企待遇第一梯队（T0级）。西安总部、技术研究院及金融板块工作环境在数字化转型后大幅升级；"
            "陕北（榆林/神木/黄陵）矿区及煤化工一线收入与年终奖极高，但基层生产岗需适应倒班或驻矿生活。"
        ),
    },
    {
        "company_key": "延长石油",
        "company_name": "陕西延长石油（集团）有限责任公司",
        "region": "陕西西安/延安/榆林",
        "tags": "世界500强 | 2026中企500强第93位 | 营收2933亿 | 博硕免笔试直通",
        "official_media_review": (
            "【官媒与世界500强榜单】我国西部地区首家世界500强企业（2025世界500强第295位），"
            "2026中国企业500强排名第93位（年营收2933.46亿元），财政贡献连续多年保持陕西省第一。"
        ),
        "salary_and_benefits": (
            "【官方校招/社招政策】五险两金、带薪年假、定期体检；成熟人才薪酬可“一事一议”。"
            "博士、985/211硕士及QS世界前30高校硕士享“直通面试（免笔试）”绿色通道，陕西对口支援地区及贫困大学生同等优先录用。"
        ),
        "folk_and_employee_review": (
            "【民间与员工口碑】油气煤化全产业链巨头，稳定性极强。西安高新区总部、研究院及数智科技等驻市单位工作生活平衡好；"
            "延安、榆林油田与炼化一线基层岗位津补贴丰厚，但野外或化工倒班强度相对较大。"
        ),
    },
    {
        "company_key": "陕投",
        "company_name": "陕西投资集团有限公司(陕投集团)",
        "region": "陕西西安/榆林/延安",
        "tags": "省国资委考核A级 | 稳增长贡献奖 | 能源+金融+投资 | 六险两金",
        "official_media_review": (
            "【陕西省国资委官方通报】荣获2025年度省属企业经营业绩考核A级企业、党建工作目标责任考核优秀企业、"
            "稳增长贡献奖及改革发展提升奖4项大奖；控股陕西能源（001286）、西部证券等上市公司。"
        ),
        "salary_and_benefits": (
            "【高校就业网与官方披露】多岗月薪1万+，覆盖煤电一体化、金融证券、科创投资及航空文旅，提供完善的五险两金与企业补充福利。"
        ),
        "folk_and_employee_review": (
            "【民间与员工口碑】陕西省属资本投资运营标杆，现金流充裕。旗下电力（清水川、赵石畔、圣地蓝热电）与金融板块待遇在省属国企中名列前茅，"
            "机关与金融岗办公氛围现代化，晋升体系规范。"
        ),
    },
    {
        "company_key": "陕建",
        "company_name": "陕西建工控股集团有限公司(陕建集团/陕建股份)",
        "region": "陕西西安/全国",
        "tags": "2026中企500强第156位 | 营收1709亿 | A股上市(600248)",
        "official_media_review": (
            "【陕西发布/上市公司半年报】入选2026中国企业500强第156位（年营收1709.55亿元），"
            "旗下陕建股份（600248）整体上市，省内基建房建市场占有率龙头，省外重点拓展长三角、粤港澳与成渝市场。"
        ),
        "salary_and_benefits": (
            "【官方薪酬披露】实行基本年薪+绩效年薪+任期激励及限制性股票激励计划，工程项目设证书补贴、驻场补贴与项目兑现奖。"
        ),
        "folk_and_employee_review": (
            "【民间与员工口碑】陕西建筑行业绝对龙头，应届生培养体系成熟，考取一建/造价师后津贴可观；"
            "但受建筑行业大环境影响，施工一线项目部需随项目流动驻场，设计院与总部机关岗更受求职者青睐。"
        ),
    },
    {
        "company_key": "陕西有色",
        "company_name": "陕西有色金属控股集团有限责任公司",
        "region": "陕西西安/宝鸡/商洛/榆林",
        "tags": "2026中企500强第196位 | 营收1430亿 | 控股宝钛股份/金钼股份",
        "official_media_review": (
            "【陕西发布官媒报道】位列2026中国企业500强第196位（年营业收入1430.00亿元），"
            "掌控钛、钼、铝、铅锌、黄金等全产业链，旗下拥有宝钛集团、金钼集团、榆林新材料等核心骨干企业。"
        ),
        "salary_and_benefits": (
            "【官方披露】五险两金、工龄工资、绩效奖金、采暖降温补贴、员工公寓及定期健康体检。"
        ),
        "folk_and_employee_review": (
            "【民间与员工口碑】受益于有色金属与稀有金属（钛、钼）高景气度，集团旗下宝钛、金钼及榆林新材料板块近年效益与年终绩效表现亮眼，技术研发岗稳定性高。"
        ),
    },
    {
        "company_key": "榆林能源",
        "company_name": "陕西榆林能源集团有限公司(榆能集团)",
        "region": "陕西榆林",
        "tags": "2026中企500强第289位 | 资产破千亿 | 营收896亿 | 榆林市属第一国企",
        "official_media_review": (
            "【陕西发布/榆能集团官网】入选2026中国企业500强第289位（年营业收入896.14亿元），"
            "注册资本95亿元，资产规模突破1000亿元，拥有杨伙盘煤电、横山煤电、榆神热电等特大型煤电一体化项目。"
        ),
        "salary_and_benefits": (
            "【官方招聘简章披露】提供极具地区竞争力的薪酬待遇、五险两金、带薪年假、员工食宿保障及多层次人才培养通道。"
        ),
        "folk_and_employee_review": (
            "【民间与员工口碑】被誉为“榆林市属国企待遇天花板”，薪资水平直接对标陕煤、国能等省属/央企驻榆单位，在榆林本地购买力与社会认可度极高。"
        ),
    },
    {
        "company_key": "陕汽",
        "company_name": "陕西汽车控股集团有限公司(陕汽控股)",
        "region": "陕西西安",
        "tags": "2026中企500强第332位 | 营收747亿 | 自建住宅+子女名校配套 | 千万创新基金",
        "official_media_review": (
            "【陕西发布/陕汽官网】位列2026中国企业500强第332位（年营业收入747.18亿元），"
            "资产总额920亿元，荣获“国家卓越级智能工厂”“国家科技进步一等奖”，重卡与新能源商用车领军企业。"
        ),
        "salary_and_benefits": (
            "【官方校招公告披露】足额缴纳五险、住房公积金、企业年金；公司自建高品质住宅区提供员工住房保障，"
            "周边配套幼儿园、小学、中学解决员工子女就学；每两年召开创新大会，设千万级创新基金奖励研发成果。"
        ),
        "folk_and_employee_review": (
            "【民间与员工口碑】西安北郊制造业标杆国企，“自建家属区+全龄段子女教育配套”在西安求职圈口碑极佳，"
            "汽车工程研究院、车联网及新能源研发岗技术成长快。"
        ),
    },
    {
        "company_key": "法士特",
        "company_name": "陕西法士特汽车传动集团有限责任公司",
        "region": "陕西西安/宝鸡",
        "tags": "七险二金 | 重型变速器全球龙头 | 制造业福利标杆",
        "official_media_review": (
            "【官媒与行业评价】全球最大的重型汽车变速器研发制造基地，国家级制造业单项冠军示范企业，连续多年各项经营指标稳居中国齿轮行业第一。"
        ),
        "salary_and_benefits": (
            "【法士特官网正式披露】提供市场竞争性薪酬及多元激励，福利方面配置“七险二金”（含补充养老保险、企业补充医疗保险）、"
            "采暖降温费、节日福利、员工公寓及免费健康体检。"
        ),
        "folk_and_employee_review": (
            "【民间与员工口碑】民间公认“陕西机械制造类国企福利天花板”，罕见的“七险二金”配置保障极全，西安高新厂区研发岗与宝鸡厂区技术岗流失率极低。"
        ),
    },
    {
        "company_key": "宝钛",
        "company_name": "宝钛集团有限公司",
        "region": "陕西宝鸡",
        "tags": "中国钛工业领军 | 本科年薪10-12万 | 硕士年薪10-15万 | 国聘信用95.12分",
        "official_media_review": (
            "【国资委/国聘官方档案】我国规模最大、体系最完整的钛及钛合金研发制造企业，综合实力位居全球钛行业前三，"
            "控股宝钛股份（600456）、宝色股份（300402），主导制造深潜器钛合金载人球舱，国聘信用评分高达95.12分。"
        ),
        "salary_and_benefits": (
            "【官方校招宣讲会明确披露】薪酬结构=职级工资+工龄工资+贡献绩效+特殊支付工资；"
            "应届本科生年收入：10-12万元/年；应届硕士生年收入：10-15万元/年（满足人才引进政策者可达13-15万/年）。"
        ),
        "folk_and_employee_review": (
            "【民间与员工口碑】宝鸡当地巨无霸国企，10-15万的应届起薪在宝鸡低房价环境下生活幸福感极高，航空航天钛材订单饱满，金属材料与机械电气专业首选。"
        ),
    },
    {
        "company_key": "长安银行",
        "company_name": "长安银行股份有限公司",
        "region": "陕西西安/各市分行",
        "tags": "官方披露职工年均工资25.85万 | 六险两金 | 五大人才培养工程",
        "official_media_review": (
            "【官方披露】陕西省委、省政府主导组建的省属法人股份制商业银行，引入延长石油、陕西煤业、陕西有色等战略股东，网点覆盖陕西全境。"
        ),
        "salary_and_benefits": (
            "【长安银行官网《工资总额情况》权威披露】全行在职职工4944人，年度清算工资总额127824.67万元，"
            "职工年平均工资达25.85万元（不含行领导）；享五险一金、企业年金、补充医疗保险、团体医疗保险及取暖降温通讯交通补贴。"
        ),
        "folk_and_employee_review": (
            "【民间与员工口碑】年均25.85万在陕西省属企业中处于极高水平，总行信息科技岗、金融市场岗及榆林/西安核心支行绩效丰厚，基层柜面与营销岗有一定揽储考核压力。"
        ),
    },
    {
        "company_key": "陕国投",
        "company_name": "陕西省国际信托股份有限公司(陕国投A)",
        "region": "陕西西安",
        "tags": "全国金融圈薪酬前三 | 省属唯一上市信托(000563) | 考核A级",
        "official_media_review": (
            "【财经媒体/上市公司年报】中西部地区唯一上市信托公司、陕西首家上市省属金融机构（000563），"
            "获评省国资委考核A级企业；在投资界披露的A股上市公司员工平均薪酬榜中位列全国金融圈前三（“钱三强”之一）。"
        ),
        "salary_and_benefits": (
            "【官方年报与行业披露】市场化高薪激励机制，六险两金齐全，总部位于西安高新区核心地段。"
        ),
        "folk_and_employee_review": (
            "【民间与员工口碑】陕西省属金融国企的“金字招牌”，应届生门槛高（偏好清北复交及985财经法学硕士），薪酬回报在西北金融圈首屈一指。"
        ),
    },
    {
        "company_key": "长安汇通",
        "company_name": "长安汇通集团有限责任公司",
        "region": "陕西西安",
        "tags": "省属国有资本运营公司 | 主体信用AAA | 历次考核全A级",
        "official_media_review": (
            "【官方公告披露】陕西省属唯一国有资本运营公司，注册资本208亿元，总资产922亿元，主体信用等级AAA，"
            "在省国资委历次年度和任期考核中均获A级等次，两次获评省政府支持陕西经济发展先进单位。"
        ),
        "salary_and_benefits": (
            "【官方社招/校招公告】对标一线国有资本投资运营平台薪酬，六险两金，聚焦科创投资、股权运作与基金业务。"
        ),
        "folk_and_employee_review": (
            "【民间与员工口碑】团队精干（人均管理资产极高），秦创原资本运作核心平台，办公环境与薪酬待遇属于省属国企顶尖水平。"
        ),
    },
    {
        "company_key": "西部机场",
        "company_name": "西部机场集团有限公司",
        "region": "陕西西安/延安/榆林/汉中/安康",
        "tags": "全国第二大跨省机场集团 | 人才成长计划 | 福利完善",
        "official_media_review": (
            "【陕西省国资委官网介绍】全国第二大跨省（区）运营的大型机场管理集团，管辖陕、甘、宁、青四省区22个机场，"
            "航空业务量占民航西北地区总量76%以上，西安咸阳国际机场三期扩建工程核心运营方。"
        ),
        "salary_and_benefits": (
            "【官方校招公告】设专项“人才成长计划”管理储备岗，五险两金、免费班车、员工食堂、年度体检及完善的轮岗培养体系。"
        ),
        "folk_and_employee_review": (
            "【民间与员工口碑】集团职能管理岗与信息科技岗口碑极佳，晋升路径清晰；机场地面保障与安检运行一线岗需适应航班早晚倒班。"
        ),
    },
    {
        "company_key": "中国西电",
        "company_name": "中国西电集团有限公司(驻陕央企总部)",
        "region": "陕西西安/宝鸡",
        "tags": "国务院国资委直属央企总部 | 特高压输配电龙头 | 工作生活平衡",
        "official_media_review": (
            "【国务院国资委/国聘主页】国务院国资委直接监管的高压、超高压、特高压输配电成套装备研发制造中央企业，总部驻西安，"
            "拥有全资及控股子企业90余家、上市公司2家（中国西电、宝光股份）。"
        ),
        "salary_and_benefits": (
            "【官方招聘公告披露】五险一金、企业年金、单身员工公寓、餐补、采暖降温补贴、带薪休假及健康体检。"
        ),
        "folk_and_employee_review": (
            "【民间与员工口碑】西安少有的“央企一级集团总部”，近年受益于国家特高压电网建设提速，订单与奖金显著回升；"
            "西高院（西安高压电器研究院）与各研究所研发岗作息规律，性价比高。"
        ),
    },
    {
        "company_key": "中铁",
        "company_name": "中铁一局集团有限公司 / 中铁二十局集团有限公司",
        "region": "陕西西安/全国",
        "tags": "驻陕基建央企主力 | 人才成长基金 | 证书与驻外补贴丰厚",
        "official_media_review": (
            "【官方简介】世界500强中国中铁/中国铁建旗下驻西安核心骨干工程局，参建青藏铁路、西安地铁及国内外大批高铁特大桥隧工程。"
        ),
        "salary_and_benefits": (
            "【官方校招披露】年功工资+岗位工资+绩效工资+津补贴；五险两金、出差补贴、高原/高温补贴；"
            "高校应届毕业生入职可额外享受专项“人才成长基金”安家津贴。"
        ),
        "folk_and_employee_review": (
            "【民间与员工口碑】起薪与安家费在工程类央企中较实在，机关总部及西安地铁本地项目部体验较好，外省工程项目部需常年驻工地，适合能接受工程一线历练的毕业生。"
        ),
    },
    {
        "company_key": "西北设计研究院",
        "company_name": "中建西北院 / 中国电建西北院 / 中国能建西北电力设计院",
        "region": "陕西西安",
        "tags": "西安三大央企甲级设计院 | 四综甲资质 | 科改示范标杆",
        "official_media_review": (
            "【官方简介】均为世界500强央企驻西安甲级勘测设计大院（电建西北院拥有陕西首家“四综甲”资质，两次获评国务院国资委“科改示范行动”标杆企业）。"
        ),
        "salary_and_benefits": (
            "【官方披露】基本工资+产值绩效+注册证书津贴，五险两金、员工食堂、健身房及高层次人才安家费。"
        ),
        "folk_and_employee_review": (
            "【民间与员工口碑】电建西北院与能建西北院因抽水蓄能、风光新能源、特高压及國際业务火爆，收入在西安设计院中稳居第一梯队；"
            "中建西北院建筑设计底蕴深厚（院士领衔），但受传统房建周期影响，绩效与项目回款挂钩较紧。"
        ),
    },
    {
        "company_key": "西安局",
        "company_name": "中国铁路西安局集团有限公司(国铁西安局)",
        "region": "陕西西安/宝鸡/安康/延安/榆林",
        "tags": "正牌铁路央企 | 转正综合月薪5000-9000元 | 户籍地优先分配",
        "official_media_review": (
            "【官方招聘公告】中国国家铁路集团全资特大型铁路运输企业，管辖陕西全省及周边核心铁路干线与高铁枢纽。"
        ),
        "salary_and_benefits": (
            "【官方招聘简章披露】实习期津贴2500-3500元/月，期满按户籍地或个人意愿优先分配；"
            "转正后综合月薪5000-9000元（含绩效、工龄奖、年终奖），足额五险两金、寒暑补贴、节假日三薪。"
        ),
        "folk_and_employee_review": (
            "【民间与员工口碑】铁饭碗代表，从不拖欠工资且公积金比例极高，能分回西安、宝鸡、安康等家门口站段非常安稳，车务/机务/工务一线需适应夜间天窗作业或倒班。"
        ),
    },
    {
        "company_key": "烟草",
        "company_name": "陕西中烟工业有限责任公司 / 陕西省烟草专卖局",
        "region": "陕西西安/宝鸡/延安/汉中/旬阳",
        "tags": "央国企待遇天花板 | 六险两金 | 公开招考入编",
        "official_media_review": (
            "【官方公告】国家烟草专卖体系驻陕核心工业与商业单位，拥有宝鸡、延安、汉中、澄城、旬阳卷烟厂及各市县专卖局。"
        ),
        "salary_and_benefits": (
            "【高校就业专栏披露】正式编制，双休+六险两金+高额公积金与企业年金，全年综合福利待遇处于陕西国企最顶端。"
        ),
        "folk_and_employee_review": (
            "【民间与员工口碑】求职圈公认“陕西待遇与稳定性双T0”，无隐形加班，公开笔面试竞争比极高，应届生需提前针对性备考行测与申论/专业课。"
        ),
    },
]


# ==============================================================================
# 3. 数据结构与手机端本地 SQLite 存储层（招聘公告表 + 企业多维评价表 + 监控源表）
# ==============================================================================

@dataclass
class JobAnnouncement:
    source: str          # 来源标识（如："企业官网"、"陕西央国企汇总"、"国务院国资委"、"国聘网"）
    company: str         # 国企/央企名称
    title: str           # 招聘公告标题
    publish_date: str    # 发布日期 (YYYY-MM-DD)
    region: str          # 工作地区/省份/地市
    detail_url: str      # 原始公告链接
    summary: str         # 岗位要求/公告详情摘要
    fetched_at: str      # 本地抓取时间戳


@dataclass
class EnterpriseReview:
    company_key: str             # 匹配关键字（如："陕煤"、"延长石油"、"宝钛"）
    company_name: str            # 企业标准全称
    region: str                  # 所在地区
    tags: str                    # 核心标签
    official_media_review: str   # 官媒报道与国资权威评级
    salary_and_benefits: str     # 官方薪酬福利披露
    folk_and_employee_review: str  # 民间、校友与员工真实评价
    live_web_snippets: str       # 手机端联网深搜的最新全网评价汇总
    updated_at: str              # 更新时间


class RecruitmentDatabase:
    def __init__(self, db_path: str = "soe_recruitment.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self) -> None:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS announcements (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL,
                    company TEXT NOT NULL,
                    title TEXT NOT NULL,
                    publish_date TEXT NOT NULL,
                    region TEXT DEFAULT '',
                    detail_url TEXT UNIQUE NOT NULL,
                    summary TEXT DEFAULT '',
                    fetched_at TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_publish_date
                ON announcements(publish_date DESC, id DESC)
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS custom_sites (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    company TEXT NOT NULL,
                    region TEXT DEFAULT '全国',
                    url TEXT UNIQUE NOT NULL,
                    enabled INTEGER DEFAULT 1
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS company_reviews (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    company_key TEXT UNIQUE NOT NULL,
                    company_name TEXT NOT NULL,
                    region TEXT DEFAULT '陕西',
                    tags TEXT DEFAULT '',
                    official_media_review TEXT DEFAULT '',
                    salary_and_benefits TEXT DEFAULT '',
                    folk_and_employee_review TEXT DEFAULT '',
                    live_web_snippets TEXT DEFAULT '',
                    updated_at TEXT NOT NULL
                )
            """)

            for site in DEFAULT_OFFICIAL_SOE_SITES:
                conn.execute("""
                    INSERT OR REPLACE INTO custom_sites (company, region, url, enabled)
                    VALUES (?, ?, ?, 1)
                """, (site["company"], site["region"], site["url"]))

            for rev in DEFAULT_ENTERPRISE_REVIEWS:
                conn.execute("""
                    INSERT INTO company_reviews (
                        company_key, company_name, region, tags,
                        official_media_review, salary_and_benefits,
                        folk_and_employee_review, live_web_snippets, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, '', ?)
                    ON CONFLICT(company_key) DO UPDATE SET
                        company_name = excluded.company_name,
                        region = excluded.region,
                        tags = excluded.tags,
                        official_media_review = excluded.official_media_review,
                        salary_and_benefits = excluded.salary_and_benefits,
                        folk_and_employee_review = CASE
                            WHEN length(company_reviews.folk_and_employee_review) > length(excluded.folk_and_employee_review)
                            THEN company_reviews.folk_and_employee_review
                            ELSE excluded.folk_and_employee_review
                        END
                """, (
                    rev["company_key"], rev["company_name"], rev["region"], rev["tags"],
                    rev["official_media_review"], rev["salary_and_benefits"],
                    rev["folk_and_employee_review"], now_str
                ))
            conn.commit()

    def add_official_site(self, company: str, url: str, region: str = "陕西") -> bool:
        """在手机端新增自定义国企官网招聘监控地址"""
        if not company.strip() or not url.strip().startswith("http"):
            return False
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO custom_sites (company, region, url, enabled)
                VALUES (?, ?, ?, 1)
            """, (company.strip(), region.strip() or "陕西", url.strip()))
            conn.commit()
        return True

    def get_enabled_official_sites(self) -> List[Dict[str, str]]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT company, region, url FROM custom_sites WHERE enabled = 1
            """).fetchall()
            return [dict(r) for r in rows]

    def upsert_many(self, items: List[JobAnnouncement]) -> int:
        """批量写入或更新招聘公告，返回新增/更新记录数"""
        changed = 0
        with sqlite3.connect(self.db_path) as conn:
            for item in items:
                cursor = conn.execute("""
                    INSERT INTO announcements (
                        source, company, title, publish_date,
                        region, detail_url, summary, fetched_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(detail_url) DO UPDATE SET
                        title = excluded.title,
                        publish_date = excluded.publish_date,
                        region = excluded.region,
                        summary = CASE
                            WHEN length(excluded.summary) > length(announcements.summary)
                            THEN excluded.summary
                            ELSE announcements.summary
                        END,
                        fetched_at = excluded.fetched_at
                """, (
                    item.source, item.company, item.title, item.publish_date,
                    item.region, item.detail_url, item.summary, item.fetched_at
                ))
                if cursor.rowcount > 0:
                    changed += 1
            conn.commit()
        return changed

    def search(
        self,
        keyword: str = "",
        source_filter: str = "ALL",
        limit: int = 200
    ) -> List[JobAnnouncement]:
        """支持多关键字组合检索及陕西省市/官网渠道筛选"""
        clauses = []
        params: List[object] = []

        if source_filter == "OFFICIAL_ONLY":
            clauses.append("source = '企业官网'")
        elif source_filter == "SHAANXI_ONLY":
            shaanxi_terms = (
                "陕西", "西安", "宝鸡", "榆林", "延安", "咸阳", "渭南", "汉中", "安康", "商洛", "铜川", "杨凌", "神木",
                "陕", "延长", "长庆", "西电", "长安", "秦", "宝钛", "西凤", "榆能", "延能", "法士特"
            )
            sub_clauses = []
            for term in shaanxi_terms:
                sub_clauses.append("(region LIKE ? OR company LIKE ? OR title LIKE ?)")
                kw_term = f"%{term}%"
                params.extend([kw_term, kw_term, kw_term])
            clauses.append(f"({' OR '.join(sub_clauses)})")

        tokens = [t.strip() for t in keyword.split() if t.strip()]
        for token in tokens:
            kw = f"%{token}%"
            clauses.append("(title LIKE ? OR company LIKE ? OR region LIKE ? OR summary LIKE ?)")
            params.extend([kw, kw, kw, kw])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT source, company, title, publish_date, region, detail_url, summary, fetched_at
            FROM announcements
            {where_sql}
            ORDER BY publish_date DESC, id DESC
            LIMIT ?
        """
        params.append(limit)

        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(sql, tuple(params)).fetchall()
            return [JobAnnouncement(**dict(r)) for r in rows]

    def match_review_for_company(self, company_or_title: str) -> Optional[EnterpriseReview]:
        """根据招聘公告的企业名称或标题，自动关联匹配该企业的官媒与民间口碑档案"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT company_key, company_name, region, tags,
                       official_media_review, salary_and_benefits,
                       folk_and_employee_review, live_web_snippets, updated_at
                FROM company_reviews
            """).fetchall()
            for r in rows:
                if r["company_key"] in company_or_title or company_or_title[:4] in r["company_name"]:
                    return EnterpriseReview(**dict(r))
        return None

    def search_reviews(self, keyword: str = "") -> List[EnterpriseReview]:
        """按关键字检索企业多维口碑评价库（匹配企业名、标签、官媒评论、薪资待遇、员工口碑）"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            tokens = [t.strip() for t in keyword.split() if t.strip()]
            clauses = []
            params: List[object] = []
            for token in tokens:
                kw = f"%{token}%"
                clauses.append(
                    "(company_name LIKE ? OR tags LIKE ? OR official_media_review LIKE ? "
                    "OR salary_and_benefits LIKE ? OR folk_and_employee_review LIKE ? "
                    "OR live_web_snippets LIKE ? OR region LIKE ?)"
                )
                params.extend([kw, kw, kw, kw, kw, kw, kw])

            where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            rows = conn.execute(f"""
                SELECT company_key, company_name, region, tags,
                       official_media_review, salary_and_benefits,
                       folk_and_employee_review, live_web_snippets, updated_at
                FROM company_reviews
                {where_sql}
                ORDER BY id ASC
            """, tuple(params)).fetchall()
            return [EnterpriseReview(**dict(r)) for r in rows]

    def update_live_review_snippets(self, company_key: str, company_name: str, live_text: str) -> None:
        """保存手机端实时联网抓取到的各平台评价摘要"""
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO company_reviews (
                    company_key, company_name, region, tags,
                    official_media_review, salary_and_benefits,
                    folk_and_employee_review, live_web_snippets, updated_at
                ) VALUES (?, ?, '陕西/全国', '实时联网采集评价', '', '', '', ?, ?)
                ON CONFLICT(company_key) DO UPDATE SET
                    live_web_snippets = excluded.live_web_snippets,
                    updated_at = excluded.updated_at
            """, (company_key, company_name, live_text, now_str))
            conn.commit()

    def append_user_note_to_review(self, company_key: str, company_name: str, user_comment: str) -> bool:
        """允许用户在手机端追加自己的面试体验、内部打听薪资或员工爆料"""
        if not company_key.strip() or not user_comment.strip():
            return False
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        note_line = f"\n[用户本地记录 {now_str}]：{user_comment.strip()}"
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO company_reviews (
                    company_key, company_name, region, tags,
                    official_media_review, salary_and_benefits,
                    folk_and_employee_review, live_web_snippets, updated_at
                ) VALUES (?, ?, '陕西', '用户自建口碑', '暂无预置官媒记录', '待补充', ?, '', ?)
                ON CONFLICT(company_key) DO UPDATE SET
                    folk_and_employee_review = company_reviews.folk_and_employee_review || ?,
                    updated_at = ?
            """, (company_key.strip(), company_name.strip() or company_key.strip(), note_line, now_str, note_line, now_str))
            conn.commit()
        return True


# ==============================================================================
# 4. 手机端直连国企官网采集 + 全网多平台企业评价实时搜索器
# ==============================================================================

class SOERecruitmentScraper:
    """
    手机端直连采集器：
    1. 并发直连陕西省属、各地市属（西安/宝鸡/榆林/延安等）及全国央企官方网站招聘专栏
    2. 实时联网聚合搜索各平台（官媒报道、职场社区、搜索引擎摘要）对目标国企的待遇与口碑评价
    """

    RECRUIT_KEYWORDS = (
        "招聘", "招考", "招录", "校招", "社招", "校园招聘", "社会招聘",
        "秋招", "春招", "补录", "引进", "选聘", "公招", "岗位", "人才",
        "公告", "启事", "拟录用", "公示", "毕业生", "实习", "竞聘", "招才引智"
    )

    IGNORE_TEXTS = (
        "首页", "登录", "注册", "联系我们", "关于我们", "网站地图",
        "隐私政策", "版权声明", "更多", "查看更多", "上一页", "下一页", "返回"
    )

    DEFAULT_HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Linux; Android 14; Mobile) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Mobile Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9",
    }

    def __init__(self, timeout: int = 10, max_workers: int = 8):
        self.timeout = timeout
        self.max_workers = max_workers

    def _new_session(self) -> requests.Session:
        sess = requests.Session()
        sess.headers.update(self.DEFAULT_HEADERS)
        return sess

    @staticmethod
    def _normalize_date(raw_text: str) -> Optional[str]:
        """从HTML容器文本或URL中提取 YYYY-MM-DD 日期"""
        if not raw_text:
            return None
        match = re.search(
            r"(20[2-3]\d)\s*[-./年]\s*(0?[1-9]|1[0-2])\s*[-./月]\s*(0?[1-9]|[12]\d|3[01])",
            raw_text
        )
        if match:
            y, m, d = match.groups()
            return f"{int(y):04d}-{int(m):02d}-{int(d):02d}"
        url_match = re.search(r"20([2-3]\d)(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])", raw_text)
        if url_match:
            y, m, d = url_match.groups()
            return f"20{y}-{m}-{d}"
        return None

    @staticmethod
    def _extract_company_from_title(title: str, fallback: str = "陕西国资/国企单位") -> str:
        cleaned = re.sub(r"^[\[【(（].*?[\]】)）]\s*", "", title.strip())
        cleaned = re.sub(r"^20\d{2}(?:年|年度|届)?", "", cleaned).strip()
        match = re.match(
            r"^([\u4e00-\u9fa5A-Za-z0-9（）()]{2,26}?(?:集团|公司|银行|电网|铁路|烟草|局|院|中心|控股|有限|研究|出版社|机场))",
            cleaned
        )
        return match.group(1) if match else fallback

    def fetch_single_official_site(self, site_info: Dict[str, str]) -> List[JobAnnouncement]:
        """通用国企官网招聘页直连解析器"""
        company = site_info["company"]
        region = site_info.get("region", "陕西")
        url = site_info["url"]
        results: List[JobAnnouncement] = []
        seen_urls = set()
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        today_str = datetime.now().strftime("%Y-%m-%d")

        sess = self._new_session()
        try:
            resp = sess.get(url, timeout=self.timeout, verify=False)
            resp.encoding = resp.apparent_encoding or "utf-8"

            content_type = resp.headers.get("Content-Type", "")
            if "application/json" in content_type or resp.text.strip().startswith("{"):
                try:
                    data = resp.json()
                    results.extend(self._parse_official_json(data, company, region, url, now_str))
                    return results
                except Exception:
                    pass

            soup = BeautifulSoup(resp.text, "html.parser")
            for a_tag in soup.find_all("a", href=True):
                href = a_tag["href"].strip()
                if not href or href.startswith(("javascript:", "#", "mailto:")):
                    continue

                raw_title = a_tag.get("title") or a_tag.get_text(" ", strip=True)
                title = re.sub(r"\s+", " ", raw_title).strip()

                if len(title) < 6 or len(title) > 120:
                    continue
                if title in self.IGNORE_TEXTS:
                    continue

                parent = a_tag.find_parent(["li", "tr", "article", "dl", "div"])
                container_text = parent.get_text(" ", strip=True) if parent else title

                is_recruit_item = any(k in title for k in self.RECRUIT_KEYWORDS) or (
                    any(k in url.lower() for k in (
                        "job", "zp", "hr", "career", "recruit", "zhaopin",
                        "sxgzw", "changanjoin", "pzhl", "xygyzb"
                    ))
                    and len(title) >= 8
                )
                if not is_recruit_item:
                    continue

                full_url = urljoin(url, href)
                if full_url in seen_urls:
                    continue
                seen_urls.add(full_url)

                pub_date = (
                    self._normalize_date(container_text)
                    or self._normalize_date(full_url)
                    or today_str
                )

                short_comp = re.sub(r"[（(].*?[)）]", "", company)
                display_title = title if short_comp[:3] in title else f"【{short_comp}】{title}"
                summary = (
                    f"来源渠道：{company}官方网站直连\n"
                    f"公告标题：{title}\n"
                    f"发布时间：{pub_date} | 地区：{region}\n"
                    f"官网地址：{full_url}\n"
                    f"摘要信息：{container_text[:240]}"
                )

                results.append(JobAnnouncement(
                    source="企业官网",
                    company=company,
                    title=display_title,
                    publish_date=pub_date,
                    region=region,
                    detail_url=full_url,
                    summary=summary,
                    fetched_at=now_str,
                ))
        except Exception as exc:
            print(f"[官网直连提示] {company} ({url}) 访问受限或超时: {exc}")

        return results

    def _parse_official_json(
        self,
        data: object,
        company: str,
        region: str,
        base_url: str,
        now_str: str
    ) -> List[JobAnnouncement]:
        """自适应递归提取国企官网 JSON 接口中的招聘列表项"""
        items: List[JobAnnouncement] = []
        today_str = datetime.now().strftime("%Y-%m-%d")

        def _walk(node: object):
            if isinstance(node, list):
                for elem in node:
                    _walk(elem)
            elif isinstance(node, dict):
                title = (
                    node.get("title")
                    or node.get("noticeTitle")
                    or node.get("jobName")
                    or node.get("positionName")
                    or node.get("name")
                )
                if isinstance(title, str) and len(title.strip()) >= 5:
                    raw_date = str(
                        node.get("publishTime")
                        or node.get("publishDate")
                        or node.get("createTime")
                        or node.get("releaseDate")
                        or ""
                    )
                    pub_date = self._normalize_date(raw_date) or today_str
                    item_id = node.get("id") or node.get("noticeId") or node.get("jobId") or ""
                    link = node.get("url") or node.get("detailUrl") or (
                        f"{base_url.rstrip('/')}#{item_id}" if item_id else base_url
                    )
                    full_url = urljoin(base_url, str(link))
                    desc = str(
                        node.get("summary")
                        or node.get("content")
                        or node.get("requirement")
                        or "请点击查看企业官网完整招聘公告及岗位要求。"
                    )
                    items.append(JobAnnouncement(
                        source="企业官网",
                        company=company,
                        title=title.strip() if company[:3] in title else f"【{company}】{title.strip()}",
                        publish_date=pub_date,
                        region=str(node.get("city") or node.get("workPlace") or region),
                        detail_url=full_url,
                        summary=re.sub(r"<[^>]+>", "", desc)[:400],
                        fetched_at=now_str,
                    ))
                else:
                    for val in node.values():
                        if isinstance(val, (list, dict)):
                            _walk(val)

        _walk(data)
        return items

    def fetch_shaanxi_soe_special_feed(self) -> List[JobAnnouncement]:
        """抓取陕西全省及西安/宝鸡/榆林/延安等地市央国企招聘公告汇总流"""
        urls = [
            "https://m.xa.bendibao.com/job/guoqizhaopin/",
            "https://m.xa.bendibao.com/job/guoqizhaopin/list2.htm",
            "https://m.xa.bendibao.com/job/guoqizhaopin/list3.htm",
        ]
        results: List[JobAnnouncement] = []
        seen = set()
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        today_str = datetime.now().strftime("%Y-%m-%d")

        sess = self._new_session()
        for page_url in urls:
            try:
                resp = sess.get(page_url, timeout=self.timeout, verify=False)
                resp.encoding = resp.apparent_encoding or "utf-8"
                soup = BeautifulSoup(resp.text, "html.parser")
                for a_tag in soup.find_all("a", href=True):
                    title = a_tag.get_text(" ", strip=True)
                    if len(title) < 8 or not any(k in title for k in self.RECRUIT_KEYWORDS):
                        continue
                    full_url = urljoin(page_url, a_tag["href"])
                    if full_url in seen:
                        continue
                    seen.add(full_url)

                    parent = a_tag.find_parent(["li", "div", "article"])
                    parent_text = parent.get_text(" ", strip=True) if parent else title
                    pub_date = self._normalize_date(parent_text) or self._normalize_date(full_url) or today_str
                    company = self._extract_company_from_title(title, fallback="陕西央国企")

                    region_label = "陕西"
                    for city in ("西安", "宝鸡", "榆林", "延安", "咸阳", "渭南", "汉中", "安康", "商洛", "铜川"):
                        if city in title:
                            region_label = f"陕西{city}"
                            break

                    results.append(JobAnnouncement(
                        source="陕西央国企汇总",
                        company=company,
                        title=title,
                        publish_date=pub_date,
                        region=region_label,
                        detail_url=full_url,
                        summary=f"陕西央国企招聘公告 | 企业：{company}\n标题：{title}\n发布日期：{pub_date}",
                        fetched_at=now_str,
                    ))
            except Exception as exc:
                print(f"[WARN] 陕西央国企汇总页抓取异常 ({page_url}): {exc}")

        return results

    def fetch_sasac_announcements(self) -> List[JobAnnouncement]:
        """抓取国务院国资委官网 - 央企招聘公告汇总专栏"""
        base_url = "http://www.sasac.gov.cn/n2588035/n2588325/n2588350/index.html"
        results: List[JobAnnouncement] = []
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        today_str = datetime.now().strftime("%Y-%m-%d")

        sess = self._new_session()
        try:
            resp = sess.get(base_url, timeout=self.timeout, verify=False)
            resp.encoding = resp.apparent_encoding or "utf-8"
            soup = BeautifulSoup(resp.text, "html.parser")

            for li in soup.select("li"):
                a_tag = li.find("a", href=True)
                if not a_tag:
                    continue
                title = a_tag.get_text(strip=True)
                if not title or len(title) < 6:
                    continue
                if not any(k in title for k in self.RECRUIT_KEYWORDS):
                    continue

                full_url = urljoin(base_url, a_tag["href"])
                date_str = (
                    self._normalize_date(li.get_text(" ", strip=True))
                    or self._normalize_date(full_url)
                    or today_str
                )
                company = self._extract_company_from_title(title, fallback="中央企业")

                results.append(JobAnnouncement(
                    source="国务院国资委",
                    company=company,
                    title=title,
                    publish_date=date_str,
                    region="陕西" if any(c in title for c in ("陕西", "西安", "宝鸡", "榆林", "延安")) else "全国",
                    detail_url=full_url,
                    summary=f"来源：国务院国资委央企招聘公告专栏 | 招聘企业：{company}\n标题：{title}",
                    fetched_at=now_str,
                ))
        except Exception as exc:
            print(f"[WARN] 国资委专栏抓取异常: {exc}")

        return results

    def fetch_iguopin_jobs(self, keyword: str = "", page: int = 1, page_size: int = 30) -> List[JobAnnouncement]:
        """抓取国聘网 (iguopin.com) 国企/央企最新岗位与公告"""
        api_url = "https://www.iguopin.com/api/jobs/v1/list"
        results: List[JobAnnouncement] = []
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        today_str = datetime.now().strftime("%Y-%m-%d")

        payload = {
            "page": page,
            "page_size": page_size,
            "keyword": keyword,
            "nature": ["国企", "央企"],
            "sort": "publish_time_desc",
        }
        sess = self._new_session()
        try:
            resp = sess.post(api_url, json=payload, timeout=self.timeout, verify=False)
            if resp.status_code == 200:
                data = resp.json()
                job_list = (
                    data.get("data", {}).get("list")
                    or data.get("result", {}).get("records")
                    or []
                )
                for item in job_list:
                    job_id = item.get("job_id") or item.get("id") or ""
                    title = item.get("job_name") or item.get("title") or "国企招聘岗位"
                    company = item.get("company_name") or "国企单位"
                    region = item.get("area_name") or item.get("city_name") or (f"陕西{keyword}" if keyword else "全国")
                    pub_date = (
                        self._normalize_date(str(item.get("publish_time") or item.get("updated_at") or ""))
                        or today_str
                    )
                    salary = item.get("salary_range") or "薪资面议"
                    edu = item.get("education_name") or "学历不限"
                    detail_url = item.get("detail_url") or f"https://www.iguopin.com/job/detail?id={job_id}"

                    summary = (
                        f"招聘单位：{company}\n"
                        f"岗位名称：{title}\n"
                        f"工作地区：{region} | 学历要求：{edu} | 薪资待遇：{salary}\n"
                        f"岗位职责与要求：{item.get('description', '请点击打开原网页查看完整公告与网申入口。')}"
                    )
                    results.append(JobAnnouncement(
                        source="国聘网",
                        company=company,
                        title=f"{company} - {title}",
                        publish_date=pub_date,
                        region=region,
                        detail_url=detail_url,
                        summary=summary,
                        fetched_at=now_str,
                    ))
        except Exception as exc:
            print(f"[WARN] 国聘网接口抓取异常: {exc}")

        return results

    def fetch_announcement_detail(self, url: str) -> Tuple[str, List[str]]:
        """手机端实时联网解析单条公告正文详情，并提取正文内嵌的企业官网网申报名链接"""
        sess = self._new_session()
        apply_links: List[str] = []
        try:
            resp = sess.get(url, timeout=self.timeout, verify=False)
            resp.encoding = resp.apparent_encoding or "utf-8"
            soup = BeautifulSoup(resp.text, "html.parser")

            for tag in soup(["script", "style", "nav", "header", "footer", "noscript"]):
                tag.decompose()

            article = (
                soup.find("div", class_=re.compile(r"(content|article|detail|main|trs_editor|news)", re.I))
                or soup.find("article")
                or soup.body
            )
            if article:
                for a_tag in article.find_all("a", href=True):
                    href = urljoin(url, a_tag["href"].strip())
                    if href.startswith("http") and href not in apply_links:
                        apply_links.append(href)

                lines = [line.strip() for line in article.get_text("\n").splitlines() if line.strip()]
                body_text = "\n".join(lines[:160])
                if body_text:
                    return body_text, apply_links[:5]
        except Exception as exc:
            return f"正文实时加载受限 ({exc})，可点击下方按钮直接在手机浏览器打开企业官网查看。", apply_links
        return f"该企业官网采用动态渲染页面，请直接点击下方【打开企业官网原网页】查看完整公告及投递简历。", apply_links

    def fetch_live_company_reviews(self, company_name: str) -> str:
        """
        手机端实时联网聚合搜索各平台对目标国企的评价（包括官媒新闻报道与职场/民间讨论摘要）
        通过移动端公开搜索接口（Bing CN / 百度资讯与社区检索）提取实时评论摘要
        """
        clean_name = re.sub(r"[（(].*?[)）]", "", company_name).strip()
        queries = [
            f"{clean_name} 待遇 薪资 员工评价 口碑",
            f"{clean_name} 国资委 考核 营收 荣誉 报道",
        ]
        snippets: List[str] = []
        sess = self._new_session()

        for q in queries:
            search_url = f"https://cn.bing.com/search?q={quote(q)}"
            try:
                resp = sess.get(search_url, timeout=self.timeout, verify=False)
                resp.encoding = "utf-8"
                soup = BeautifulSoup(resp.text, "html.parser")
                for item in soup.select("li.b_algo")[:4]:
                    h2 = item.find("h2")
                    caption = item.find("p") or item.find("div", class_="b_caption")
                    if h2 and caption:
                        title_txt = h2.get_text(" ", strip=True)
                        desc_txt = caption.get_text(" ", strip=True)
                        entry = f"• 【{title_txt}】\n  {desc_txt}"
                        if entry not in snippets:
                            snippets.append(entry)
            except Exception as exc:
                print(f"[口碑深搜提示] {q} 检索异常: {exc}")

        if not snippets:
            return (
                f"暂未从外部搜索页提取到新的增量网页摘要（可能受当前移动网络策略限制）。\n"
                f"您可直接参考上方已内置的《{clean_name}》官媒评级、薪酬披露与员工口碑档案。"
            )
        return "\n\n".join(snippets[:6])

    def sync_all_sources(
        self,
        official_sites: List[Dict[str, str]],
        progress_callback=None
    ) -> List[JobAnnouncement]:
        """手机端多线程并发直连抓取所有国企官网与综合渠道"""
        aggregated: List[JobAnnouncement] = []
        total_tasks = len(official_sites) + 4
        completed = 0

        with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            future_map = {
                executor.submit(self.fetch_single_official_site, site): site["company"]
                for site in official_sites
            }
            future_map[executor.submit(self.fetch_shaanxi_soe_special_feed)] = "陕西全省央国企招聘汇总"
            future_map[executor.submit(self.fetch_sasac_announcements)] = "国务院国资委"
            future_map[executor.submit(self.fetch_iguopin_jobs, "陕西")] = "国聘网(陕西省市国企专区)"
            future_map[executor.submit(self.fetch_iguopin_jobs, "")] = "国聘网(全国央国企)"

            for future in concurrent.futures.as_completed(future_map):
                source_name = future_map[future]
                completed += 1
                try:
                    records = future.result()
                    aggregated.extend(records)
                except Exception as exc:
                    print(f"[WARN] {source_name} 同步异常: {exc}")

                if progress_callback:
                    progress_callback(completed, total_tasks, source_name, len(aggregated))

        aggregated.sort(
            key=lambda x: (x.publish_date, 1 if x.source == "企业官网" else 0),
            reverse=True
        )
        return aggregated


# ==============================================================================
# 5. 命令行与 Kivy 安卓 APK 双模运行入口（整合招聘公告 + 全网口碑评价系统）
# ==============================================================================

def get_android_safe_db_path(filename: str = "soe_recruitment.db") -> str:
    """在 Android 系统上自动使用 App 私有可写目录，避免存储权限报错"""
    try:
        from kivy.app import App
        from kivy.utils import platform
        if platform == "android":
            app = App.get_running_app()
            if app and getattr(app, "user_data_dir", None):
                os.makedirs(app.user_data_dir, exist_ok=True)
                return os.path.join(app.user_data_dir, filename)
    except Exception:
        pass
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)


def format_review_block(rev: EnterpriseReview) -> str:
    """将企业的官媒评价、官方薪酬披露、民间员工口碑格式化为清晰卡片文本"""
    parts = [
        f"★ 【企业口碑档案】{rev.company_name} ({rev.region})",
        f"【核心标签】{rev.tags}",
        f"【官媒与国资评价】{rev.official_media_review}",
        f"【薪酬与福利披露】{rev.salary_and_benefits}",
        f"【民间与员工评论】{rev.folk_and_employee_review}",
    ]
    if rev.live_web_snippets.strip():
        parts.append(f"【全网实时深搜动态 ({rev.updated_at})】\n{rev.live_web_snippets}")
    return "\n\n".join(parts)


def run_cli_mode(db: RecruitmentDatabase, scraper: SOERecruitmentScraper) -> None:
    sites = db.get_enabled_official_sites()
    print("=" * 80)
    print(f" 正在启动手机端直连模式：并发抓取 {len(sites)} 家陕西(含宝鸡/榆林/延安等)及全国央国企官网...")
    print("=" * 80)

    def _cli_progress(done: int, total: int, name: str, count: int):
        print(f"  -> [{done:02d}/{total:02d}] 已完成 {name} 抓取，累计获取 {count} 条公告")

    items = scraper.sync_all_sources(sites, progress_callback=_cli_progress)
    added = db.upsert_many(items)
    print(f"\n[同步完成] 本次共获取 {len(items)} 条公告，新增/更新 {added} 条（已按时间倒序排列）。\n")

    source_filter = "ALL"
    while True:
        cmd = input(
            f"[当前筛选: {source_filter}] 输入关键字搜索公告 | 输入 #序号 查看公告+企业口碑 | "
            "输入 @关键字 查企业官媒/民间口碑库 | 输入 @@企业名 实时联网深搜全网评价 | "
            "输入 !sx 仅看陕西央国企 | 输入 !o 仅看官网 | 输入 !a 看全部 | 输入 q 退出: "
        ).strip()

        if cmd.lower() == "q":
            break
        if cmd.lower() == "!sx":
            source_filter = "SHAANXI_ONLY"
            print("已切换为：仅显示【陕西省属、西安/宝鸡/榆林/延安等地市属国企及驻陕央企】招聘信息。\n")
            continue
        if cmd.lower() == "!o":
            source_filter = "OFFICIAL_ONLY"
            print("已切换为：仅显示【企业官网】直连招聘信息。\n")
            continue
        if cmd.lower() == "!a":
            source_filter = "ALL"
            print("已切换为：显示【全部渠道】招聘信息。\n")
            continue

        # 实时联网深搜某企业全网评价
        if cmd.startswith("@@"):
            target_comp = cmd[2:].strip()
            if target_comp:
                print(f"正在联网深搜《{target_comp}》在各平台的官媒与民间评价...")
                live_txt = scraper.fetch_live_company_reviews(target_comp)
                db.update_live_review_snippets(target_comp, target_comp, live_txt)
                print("\n" + "=" * 80)
                print(live_txt)
                print("=" * 80 + "\n")
            continue

        # 检索内置+实时企业口碑评价库
        if cmd.startswith("@"):
            rev_kw = cmd[1:].strip()
            reviews = db.search_reviews(rev_kw)
            if not reviews:
                print(f"未在本地口碑库中找到匹配 '{rev_kw}' 的企业，可使用 @@{rev_kw} 实时联网深搜。\n")
            else:
                print(f"\n共找到 {len(reviews)} 家央国企多维评价档案：")
                for idx, rev in enumerate(reviews, start=1):
                    print("\n" + "-" * 80)
                    print(f"[{idx:02d}] " + format_review_block(rev))
                print("-" * 80 + "\n")
            continue

        records = db.search(
            keyword="" if cmd.startswith("#") else cmd,
            source_filter=source_filter,
            limit=80
        )

        if cmd.startswith("#") and cmd[1:].isdigit():
            idx = int(cmd[1:]) - 1
            if 0 <= idx < len(records):
                target = records[idx]
                print("\n" + "=" * 80)
                print(f"【公告标题】{target.title}")
                print(f"【招聘单位】{target.company}  | 【渠道】{target.source}")
                print(f"【发布日期】{target.publish_date} | 【地区】{target.region}")
                print(f"【官网链接】{target.detail_url}")
                print("-" * 80)
                body, apply_links = scraper.fetch_announcement_detail(target.detail_url)
                print(body)
                if apply_links:
                    print("\n【正文内嵌官网网申/附件链接】")
                    for lk in apply_links:
                        print(f"  - {lk}")

                matched_rev = db.match_review_for_company(f"{target.company} {target.title}")
                if matched_rev:
                    print("\n" + "-" * 80)
                    print(format_review_block(matched_rev))
                print("=" * 80 + "\n")
            else:
                print("序号超出范围。\n")
            continue

        if not records:
            print("未找到匹配的国企招聘公告。\n")
            continue

        print(f"\n共找到 {len(records)} 条招聘公告（按发布时间倒序）：")
        for i, rec in enumerate(records, start=1):
            print(f"[{i:02d}] {rec.publish_date} | [{rec.source}] {rec.title} ({rec.region})")
        print()


def run_kivy_android_app(scraper: SOERecruitmentScraper) -> None:
    """
    Kivy 安卓手机端 UI 主程序：
    同时集成【最新招聘公告直连】与【央国企官媒/民间/员工多维口碑评价库】两大核心板块
    """
    from kivy.app import App
    from kivy.clock import Clock
    from kivy.core.text import DEFAULT_FONT, LabelBase
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.button import Button
    from kivy.uix.label import Label
    from kivy.uix.popup import Popup
    from kivy.uix.scrollview import ScrollView
    from kivy.uix.textinput import TextInput

    # 注册打包内置的中文字体为 Kivy 全局默认字体，避免 Android 上中文显示为方块
    bundled_font = os.path.join(os.path.dirname(os.path.abspath(__file__)), "zh_font.ttf")
    if os.path.exists(bundled_font):
        LabelBase.register(
            name=DEFAULT_FONT,
            fn_regular=bundled_font,
            fn_bold=bundled_font,
            fn_italic=bundled_font,
            fn_bolditalic=bundled_font,
        )

    class SOERecruitmentApp(App):
        def build(self):
            self.title = "陕西及全国央国企招聘与口碑通"
            self.db = RecruitmentDatabase(get_android_safe_db_path())
            self.view_mode = "JOBS"       # JOBS（看招聘公告） 或 REVIEWS（看企业评价口碑）
            self.source_filter = "ALL"    # ALL / SHAANXI_ONLY / OFFICIAL_ONLY

            root = BoxLayout(orientation="vertical", padding=10, spacing=8)

            # 第一行：搜索输入框 + 搜索按钮 + 直连刷新按钮
            top_bar = BoxLayout(size_hint_y=None, height="46dp", spacing=6)
            self.search_input = TextInput(
                hint_text="搜国企/城市/岗位/待遇 (如: 陕煤 宝钛 榆能 七险二金)...",
                multiline=False,
            )
            self.search_input.bind(on_text_validate=lambda *_: self.refresh_current_view())

            search_btn = Button(text="搜索", size_hint_x=None, width="64dp")
            search_btn.bind(on_release=lambda *_: self.refresh_current_view())

            sync_btn = Button(text="直连刷新", size_hint_x=None, width="82dp")
            sync_btn.bind(on_release=lambda *_: self.trigger_online_sync())

            top_bar.add_widget(self.search_input)
            top_bar.add_widget(search_btn)
            top_bar.add_widget(sync_btn)
            root.add_widget(top_bar)

            # 第二行：板块切换（招聘公告 vs 企业口碑库） + 渠道筛选 + 添加官网/写评价
            nav_bar = BoxLayout(size_hint_y=None, height="42dp", spacing=6)
            self.mode_btn = Button(
                text="切换至：【企业口碑评价库】",
                size_hint_x=0.38
            )
            self.mode_btn.bind(on_release=lambda *_: self.toggle_view_mode())

            self.filter_btn = Button(
                text="筛选：全部央国企",
                size_hint_x=0.38
            )
            self.filter_btn.bind(on_release=lambda *_: self.toggle_source_filter())

            self.action_btn = Button(
                text="+添加官网/点评",
                size_hint_x=0.24
            )
            self.action_btn.bind(on_release=lambda *_: self.open_custom_action_popup())

            nav_bar.add_widget(self.mode_btn)
            nav_bar.add_widget(self.filter_btn)
            nav_bar.add_widget(self.action_btn)
            root.add_widget(nav_bar)

            # 状态与进度提示栏
            self.status_label = Label(
                text="正在启动登录自动更新：手机直连陕西各市及全国央国企官网抓取中...",
                size_hint_y=None,
                height="26dp",
            )
            root.add_widget(self.status_label)

            # 列表滚动区
            self.scroll = ScrollView()
            self.list_layout = BoxLayout(
                orientation="vertical",
                size_hint_y=None,
                spacing=6,
            )
            self.list_layout.bind(minimum_height=self.list_layout.setter("height"))
            self.scroll.add_widget(self.list_layout)
            root.add_widget(self.scroll)

            # 先展示本地缓存，同时立即触发登录自动联网更新
            self.refresh_current_view()
            Clock.schedule_once(lambda *_: self.trigger_online_sync(), 0.2)
            return root

        def toggle_view_mode(self):
            if self.view_mode == "JOBS":
                self.view_mode = "REVIEWS"
                self.mode_btn.text = "切换至：【最新招聘公告】"
                self.status_label.text = "当前模式：央国企多维评价库（官媒评级 + 薪酬披露 + 民间与员工评论）"
            else:
                self.view_mode = "JOBS"
                self.mode_btn.text = "切换至：【企业口碑评价库】"
                self.status_label.text = "当前模式：最新招聘公告列表（按发布时间倒序）"
            self.refresh_current_view()

        def toggle_source_filter(self):
            if self.source_filter == "ALL":
                self.source_filter = "SHAANXI_ONLY"
                self.filter_btn.text = "筛选：仅陕西省市国企"
            elif self.source_filter == "SHAANXI_ONLY":
                self.source_filter = "OFFICIAL_ONLY"
                self.filter_btn.text = "筛选：仅企业官网直连"
            else:
                self.source_filter = "ALL"
                self.filter_btn.text = "筛选：全部央国企"
            self.refresh_current_view()

        def trigger_online_sync(self):
            sites = self.db.get_enabled_official_sites()
            self.status_label.text = f"手机正在并发直连 {len(sites)} 家陕西省市与全国央国企官网..."

            def _progress(done: int, total: int, name: str, count: int):
                Clock.schedule_once(
                    lambda *_: setattr(
                        self.status_label,
                        "text",
                        f"直连同步中 [{done}/{total}] {name} | 已抓取 {count} 条"
                    ),
                    0
                )

            def _worker():
                items = scraper.sync_all_sources(sites, progress_callback=_progress)
                added = self.db.upsert_many(items)
                Clock.schedule_once(
                    lambda *_: self._on_sync_done(len(items), added), 0
                )

            threading.Thread(target=_worker, daemon=True).start()

        def _on_sync_done(self, total: int, added: int):
            now_str = datetime.now().strftime("%H:%M:%S")
            self.status_label.text = f"最后同步 {now_str} | 获取 {total} 条公告 (新增/更新 {added} 条)"
            self.refresh_current_view()

        def refresh_current_view(self):
            if self.view_mode == "REVIEWS":
                self.render_reviews_list()
            else:
                self.render_jobs_list()

        def render_jobs_list(self):
            self.list_layout.clear_widgets()
            kw = self.search_input.text.strip()
            records = self.db.search(
                keyword=kw,
                source_filter=self.source_filter,
                limit=150
            )
            if not records:
                self.list_layout.add_widget(
                    Label(
                        text="暂无匹配的国企招聘公告，请点击【直连刷新】或更换关键字",
                        size_hint_y=None,
                        height="48dp"
                    )
                )
                return

            for rec in records:
                badge = "★官网" if rec.source == "企业官网" else rec.source
                has_rev = self.db.match_review_for_company(f"{rec.company} {rec.title}")
                rev_tag = " [含口碑档案]" if has_rev else ""
                btn = Button(
                    text=f"[{rec.publish_date}] [{badge}] {rec.title} ({rec.region}){rev_tag}",
                    size_hint_y=None,
                    height="60dp",
                    halign="left",
                    valign="middle",
                )
                btn.bind(
                    size=lambda instance, value: setattr(
                        instance, "text_size", (value[0] - 20, None)
                    )
                )
                btn.bind(on_release=lambda _, item=rec: self.show_job_detail_popup(item))
                self.list_layout.add_widget(btn)

        def render_reviews_list(self):
            self.list_layout.clear_widgets()
            kw = self.search_input.text.strip()
            reviews = self.db.search_reviews(kw)
            if not reviews:
                self.list_layout.add_widget(
                    Label(
                        text="未找到匹配的企业口碑档案，可点击右上角【+添加官网/点评】或直接联网深搜",
                        size_hint_y=None,
                        height="48dp"
                    )
                )
                return

            for rev in reviews:
                btn = Button(
                    text=f"【{rev.company_name}】({rev.region})\n标签：{rev.tags}",
                    size_hint_y=None,
                    height="64dp",
                    halign="left",
                    valign="middle",
                )
                btn.bind(
                    size=lambda instance, value: setattr(
                        instance, "text_size", (value[0] - 20, None)
                    )
                )
                btn.bind(on_release=lambda _, r=rev: self.show_review_detail_popup(r))
                self.list_layout.add_widget(btn)

        def show_job_detail_popup(self, item: JobAnnouncement):
            box = BoxLayout(orientation="vertical", padding=10, spacing=8)
            matched_rev = self.db.match_review_for_company(f"{item.company} {item.title}")
            rev_preview = (
                "\n\n" + "=" * 46 + "\n" + format_review_block(matched_rev)
                if matched_rev
                else f"\n\n[提示] 点击下方【联网深搜该企评价】可实时抓取全网对 {item.company} 的官媒与员工评价。"
            )

            detail_label = Label(
                text=f"正在从 {item.company} 官网加载招聘正文...\n\n{item.summary}{rev_preview}",
                size_hint_y=None,
                halign="left",
                valign="top",
            )
            detail_label.bind(
                width=lambda instance, value: setattr(instance, "text_size", (value, None)),
                texture_size=lambda instance, value: setattr(instance, "height", value[1]),
            )
            sv = ScrollView()
            sv.add_widget(detail_label)
            box.add_widget(sv)

            action_bar = BoxLayout(size_hint_y=None, height="46dp", spacing=6)
            open_web_btn = Button(text="打开官网原网页投递")

            def _open_url(*_):
                try:
                    webbrowser.open(item.detail_url)
                except Exception as exc:
                    self.status_label.text = f"打开浏览器失败：{exc}"

            open_web_btn.bind(on_release=_open_url)

            live_rev_btn = Button(text="联网深搜该企评价")
            close_btn = Button(text="关闭", size_hint_x=None, width="76dp")
            popup = Popup(title=f"{item.company} ({item.source})", content=box, size_hint=(0.96, 0.92))
            close_btn.bind(on_release=popup.dismiss)

            def _trigger_live_review(*_):
                detail_label.text += f"\n\n>>> 正在实时联网检索各平台对【{item.company}】的评价..."

                def _rev_worker():
                    live_txt = scraper.fetch_live_company_reviews(item.company)
                    self.db.update_live_review_snippets(item.company[:6], item.company, live_txt)
                    updated_block = f"\n\n--- 全网实时深搜评价 ({item.company}) ---\n{live_txt}"
                    Clock.schedule_once(
                        lambda *_: setattr(detail_label, "text", detail_label.text + updated_block),
                        0
                    )

                threading.Thread(target=_rev_worker, daemon=True).start()

            live_rev_btn.bind(on_release=_trigger_live_review)

            action_bar.add_widget(open_web_btn)
            action_bar.add_widget(live_rev_btn)
            action_bar.add_widget(close_btn)
            box.add_widget(action_bar)
            popup.open()

            def _load_body():
                body, apply_links = scraper.fetch_announcement_detail(item.detail_url)
                links_text = ""
                if apply_links:
                    links_text = "\n\n--- 正文内嵌官网报名/附件链接 ---\n" + "\n".join(apply_links)
                full_text = (
                    f"【公告标题】{item.title}\n"
                    f"【招聘企业】{item.company}  |  【来源渠道】{item.source}\n"
                    f"【发布时间】{item.publish_date}  |  【地区】{item.region}\n"
                    f"【官网链接】{item.detail_url}\n\n"
                    f"--- 招聘公告详情 ---\n{body}{links_text}{rev_preview}"
                )
                Clock.schedule_once(lambda *_: setattr(detail_label, "text", full_text), 0)

            threading.Thread(target=_load_body, daemon=True).start()

        def show_review_detail_popup(self, rev: EnterpriseReview):
            box = BoxLayout(orientation="vertical", padding=10, spacing=8)
            detail_label = Label(
                text=format_review_block(rev),
                size_hint_y=None,
                halign="left",
                valign="top",
            )
            detail_label.bind(
                width=lambda instance, value: setattr(instance, "text_size", (value, None)),
                texture_size=lambda instance, value: setattr(instance, "height", value[1]),
            )
            sv = ScrollView()
            sv.add_widget(detail_label)
            box.add_widget(sv)

            action_bar = BoxLayout(size_hint_y=None, height="46dp", spacing=6)
            live_btn = Button(text="联网深搜最新官媒/民间评价")
            jobs_btn = Button(text="查看该企招聘公告")
            close_btn = Button(text="关闭", size_hint_x=None, width="76dp")

            popup = Popup(title=f"企业口碑档案 - {rev.company_name}", content=box, size_hint=(0.96, 0.90))
            close_btn.bind(on_release=popup.dismiss)

            def _search_live(*_):
                detail_label.text += f"\n\n>>> 正在手机端联网检索《{rev.company_name}》最新全网评价..."

                def _worker():
                    live_txt = scraper.fetch_live_company_reviews(rev.company_name)
                    self.db.update_live_review_snippets(rev.company_key, rev.company_name, live_txt)
                    refreshed = self.db.match_review_for_company(rev.company_name)
                    if refreshed:
                        Clock.schedule_once(
                            lambda *_: setattr(detail_label, "text", format_review_block(refreshed)),
                            0
                        )

                threading.Thread(target=_worker, daemon=True).start()

            def _jump_to_jobs(*_):
                popup.dismiss()
                self.view_mode = "JOBS"
                self.mode_btn.text = "切换至：【企业口碑评价库】"
                self.search_input.text = rev.company_key
                self.refresh_current_view()

            live_btn.bind(on_release=_search_live)
            jobs_btn.bind(on_release=_jump_to_jobs)

            action_bar.add_widget(live_btn)
            action_bar.add_widget(jobs_btn)
            action_bar.add_widget(close_btn)
            box.add_widget(action_bar)
            popup.open()

        def open_custom_action_popup(self):
            box = BoxLayout(orientation="vertical", padding=10, spacing=6)
            comp_input = TextInput(
                hint_text="输入国企名称（如：榆林能源集团 / 宝钛集团）",
                multiline=False,
                size_hint_y=None,
                height="42dp"
            )
            region_input = TextInput(
                hint_text="输入所属地区（如：陕西榆林 / 陕西宝鸡）",
                text="陕西",
                multiline=False,
                size_hint_y=None,
                height="42dp"
            )
            url_input = TextInput(
                hint_text="若添加官网监控：输入官网招聘页 URL (https://...)",
                multiline=False,
                size_hint_y=None,
                height="42dp"
            )
            note_input = TextInput(
                hint_text="若记录企业评价：输入打听到的薪资待遇/面试体验/员工评价...",
                multiline=True,
                size_hint_y=None,
                height="72dp"
            )

            box.add_widget(Label(text="功能一：新增自定义国企官网直连 | 功能二：追加民间/员工口碑记录", size_hint_y=None, height="28dp"))
            box.add_widget(comp_input)
            box.add_widget(region_input)
            box.add_widget(url_input)
            box.add_widget(note_input)

            btn_bar = BoxLayout(size_hint_y=None, height="44dp", spacing=6)
            save_site_btn = Button(text="保存官网并抓取")
            save_note_btn = Button(text="保存企业评价笔记")
            cancel_btn = Button(text="取消", size_hint_x=None, width="72dp")
            btn_bar.add_widget(save_site_btn)
            btn_bar.add_widget(save_note_btn)
            btn_bar.add_widget(cancel_btn)
            box.add_widget(btn_bar)

            popup = Popup(title="新增国企官网或追加企业评价", content=box, size_hint=(0.94, 0.72))
            cancel_btn.bind(on_release=popup.dismiss)

            def _save_site(*_):
                if self.db.add_official_site(comp_input.text, url_input.text, region_input.text):
                    popup.dismiss()
                    self.trigger_online_sync()
                else:
                    self.status_label.text = "添加官网失败：请填写有效的国企名称与 http/https 网址"

            def _save_note(*_):
                if self.db.append_user_note_to_review(comp_input.text[:6], comp_input.text, note_input.text):
                    popup.dismiss()
                    self.view_mode = "REVIEWS"
                    self.mode_btn.text = "切换至：【最新招聘公告】"
                    self.refresh_current_view()
                    self.status_label.text = f"已成功为《{comp_input.text}》追加本地口碑点评"
                else:
                    self.status_label.text = "保存点评失败：请填写国企名称与评价内容"

            save_site_btn.bind(on_release=_save_site)
            save_note_btn.bind(on_release=_save_note)
            popup.open()

    SOERecruitmentApp().run()


if __name__ == "__main__":
    crawler = SOERecruitmentScraper()

    if os.environ.get("FORCE_CLI") != "1":
        try:
            import kivy  # noqa: F401
            run_kivy_android_app(crawler)
        except ImportError:
            database = RecruitmentDatabase(get_android_safe_db_path())
            run_cli_mode(database, crawler)
    else:
        database = RecruitmentDatabase(get_android_safe_db_path())
        run_cli_mode(database, crawler)