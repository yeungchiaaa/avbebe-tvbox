# -*- coding: utf-8 -*-
# 18AV - FongMi/TVBox Python spider
# 用法：TVBox 配置 sites[].type=3, api 指向本文件 URL（不需要 ext）
# 注意：須先在 App 的「模組」頁安裝 Python 模組，否則 py 爬蟲無法載入
# 站點：https://18av.mm-cg.com/zh/（JAV 聚合站）
# 分類列表：/{分類}_list/all/{頁}.html，每頁 24 部
# 搜尋：/fc_search/all/{關鍵字}/{頁}.html
# 詳情：/{分類}_content/{數字ID}/{番號}.html（動畫類：/animation_content/{ID}/content.html）
# 播放說明：
#   - 正片連結藏在加密的 JS 變數 mvarr 裡，靜態 HTML 抓不到 token，
#     因此 playerContent 先以 Web 解析回傳詳情頁，由 FongMi 內建瀏覽器開網頁播放器播放
#     （瀏覽器實測：play.php 內嵌 Plyr 播放器可正常播放，m3u8 在 streamfastpro.com CDN，
#      無 Referer / IP 綁定，抓回即 200）
#   - 若日後找到 mvarr 的靜態來源，可再升級為直接回傳 m3u8
import re
import html
import requests
from urllib.parse import quote
from base.spider import Spider


class Spider(Spider):
    def getName(self):
        return "18AV"

    def init(self, extend=""):
        self.host = 'https://18av.mm-cg.com'
        self.base = self.host + '/zh'
        self.ua = 'Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36'
        self.header = {'User-Agent': self.ua, 'Referer': self.base + '/'}
        self.timeout = 20
        self.session = requests.Session()
        self.session.headers.update(self.header)
        self.cats = [
            ('chinese', '中文字幕AV'),
            ('censored', '有碼AV'),
            ('uncensored', '無碼AV'),
            ('amateurjav', '素人AV'),
            ('reducing-mosaic', '無碼破解'),
            ('animation', 'H動畫'),
            ('CensoredAnimation', 'H有碼動畫'),
            ('UncensoredAnimation', 'H無碼動畫'),
            ('tdAnimation', 'H 3D動畫'),
            ('dt', '國產自拍'),
        ]

    def _get(self, url):
        try:
            r = self.session.get(url, timeout=self.timeout)
            r.encoding = 'utf-8'
            return r.text if r.status_code == 200 else ''
        except Exception:
            return ''

    def _parse_list(self, html_text):
        # 卡片：<div class='post video_9s'> … <img src='海報'> … <h3><a href="詳情">標題</a></h3> … <div class='meta'>日期</div>
        # 注意：<a> 帶 target="_top" 且 href 在後；<img> 的 src 用單引號
        videos = []
        for block in re.split(r"<div class='post video_9s'>", html_text)[1:]:
            tm = re.search(r"<h3[^>]*>.*?<a[^>]*href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", block, re.S)
            if not tm:
                continue
            href = tm.group(1)
            name = html.unescape(re.sub(r'<[^>]+>', '', tm.group(2))).strip()
            pm = re.search(r"<img[^>]*src=[\"']([^\"']+)[\"']", block)
            pic = pm.group(1) if pm else ''
            dm = re.search(r"<div class='meta'>([^<]*)</div>", block)
            remarks = dm.group(1).strip() if dm else ''
            if href and name:
                if href.startswith('/'):
                    href = self.host + href
                videos.append({'vod_id': href, 'vod_name': name, 'vod_pic': pic, 'vod_remarks': remarks})
        return videos

    def isVideoFormat(self, url):
        return bool(re.search(r'\.(m3u8|mp4|flv|avi|mkv|ts)(\?|$)', url, re.I))

    def manualVideoCheck(self):
        return False

    def homeContent(self, filter):
        classes = [{'type_id': s, 'type_name': n} for s, n in self.cats]
        return {'class': classes, 'list': []}

    def homeVideoContent(self):
        html_text = self._get(self.base + '/')
        return {'list': self._parse_list(html_text)}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg) if pg else 1
        html_text = self._get(self.base + '/' + tid + '_list/all/' + str(pg) + '.html')
        videos = self._parse_list(html_text)
        return {'list': videos, 'page': pg, 'pagecount': pg + 1 if videos else pg, 'limit': 24, 'total': 99999}

    def detailContent(self, ids):
        url = ids[0] if isinstance(ids, list) else ids
        html_text = self._get(url)

        # 標題：<h1>
        name = ''
        hm = re.search(r'<h1[^>]*>(.*?)</h1>', html_text, re.S)
        if hm:
            name = html.unescape(re.sub(r'<[^>]+>', '', hm.group(1))).strip()

        # JSON-LD VideoObject：thumbnailUrl / description / uploadDate
        pic = ''
        desc = ''
        remarks = ''
        jm = re.search(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', html_text, re.S)
        if jm:
            js = jm.group(1)
            pm = re.search(r'"thumbnailUrl"\s*:\s*"([^"]+)"', js)
            if pm:
                pic = pm.group(1)
            dm = re.search(r'"description"\s*:\s*"([^"]*)"', js)
            if dm:
                desc = html.unescape(dm.group(1)).strip()
            um = re.search(r'"uploadDate"\s*:\s*"([^"]+)"', js)
            if um:
                remarks = um.group(1).strip()
        # 動畫類無 JSON-LD：從 #player-wrap 的 <img> 取海報
        if not pic:
            wm = re.search(r'<div id="player-wrap"[^>]*>.*?<img[^>]*src="([^"]+)"', html_text, re.S)
            if wm:
                pic = wm.group(1)
        if not desc:
            mm = re.search(r'<meta[^>]+name="description"[^>]+content="([^"]*)"', html_text)
            if mm:
                desc = html.unescape(mm.group(1)).strip()
        if not name:
            tm = re.search(r'<title>([^<]*)</title>', html_text)
            if tm:
                name = html.unescape(tm.group(1)).strip()

        vod = {
            'vod_id': url,
            'vod_name': name or '未知',
            'vod_pic': pic,
            'vod_content': desc,
            'vod_remarks': remarks,
            'vod_play_from': '在线播放',
            'vod_play_url': '播放$' + url,
        }
        return {'list': [vod]}

    def searchContent(self, key, quick, pg="1"):
        pg = int(pg) if pg else 1
        html_text = self._get(self.base + '/fc_search/all/' + quote(key) + '/' + str(pg) + '.html')
        videos = self._parse_list(html_text)
        return {'list': videos, 'page': pg}

    def playerContent(self, flag, id, vipFlags):
        # 18av 正片連結由加密 JS（mvarr）動態產生，靜態抓不到 token；
        # 用嗅探（parse 1，不帶 jx）讓 FongMi 以 WebView 載入詳情頁並嗅探影片請求。
        # 同時帶上已同意 TOS 的 cookie，免得彈出條款視窗阻住載入。
        return {
            'parse': 1,
            'url': id,
            'header': {
                'Referer': self.base + '/',
                'User-Agent': self.ua,
                'Cookie': 'javascript_cookie_AgreeTOS_save1=javascript_cookie_AgreeTOS_save2',
            },
            'playUrl': '',
        }

    def localProxy(self, param):
        return None
