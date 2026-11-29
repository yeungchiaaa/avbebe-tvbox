# -*- coding: utf-8 -*-
# SupJav - FongMi/TVBox Python spider
# 用法：TVBox 配置 sites[].type=3, api 指向本文件 URL（不需要 ext）
# 注意：須先在 App 的「模組」頁安裝 Python 模組，否則 py 爬蟲無法載入
# 站點：https://supjav.com/zh/（JAV 聚合站，WordPress）
# 注意：本站有 Cloudflare 保護，數據中心 IP 會被硬擋（403）；
#   手機網絡 IP 較少被擋，須由用家裝置實測。結構以 2026-05 Wayback 快照為準。
# 分類列表：/zh/category/{slug}/page/{n}，每頁 24 部
# 搜尋：/zh/?s={關鍵字}，翻頁 /zh/page/{n}/?s={關鍵字}
# 詳情：/zh/{數字ID}.html
# 播放說明：
#   - 詳情頁播放器結構未能取得（Cloudflare 擋住，Wayback 無詳情頁快照），
#     因此 playerContent 用嗅探（parse 1，不帶 jx）讓 FongMi 以 WebView
#     載入詳情頁並嗅探影片請求。
#   - 若日後確認到直接影片連結，可再升級為直接回傳 m3u8/mp4
import re
import html
import requests
from urllib.parse import quote
from base.spider import Spider


class Spider(Spider):
    def getName(self):
        return "SupJav"

    def init(self, extend=""):
        self.host = 'https://supjav.com'
        self.base = self.host + '/zh'
        self.ua = 'Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36'
        self.header = {'User-Agent': self.ua, 'Referer': self.base + '/'}
        self.timeout = 20
        self.session = requests.Session()
        self.session.headers.update(self.header)
        # (路徑, 名稱)：路徑為 /zh/ 之後的部份；熱門不是 category，路徑不同
        self.cats = [
            ('category/censored-jav', '有碼'),
            ('category/uncensored-jav', '無碼'),
            ('category/chinese-subtitles', '中文字幕'),
            ('category/english-subtitles', '英文字幕'),
            ('category/amateur', '素人'),
            ('category/reducing-mosaic', '無碼破解'),
            ('popular', '熱門'),
        ]
        self._page_totals = {}

    def _get(self, url):
        try:
            r = self.session.get(url, timeout=self.timeout)
            r.encoding = 'utf-8'
            return r.text if r.status_code == 200 else ''
        except Exception:
            return ''

    def _parse_list(self, html_text):
        # 卡片：<div class="post"> … <a class="img" href="詳情"><img data-original="海報" class="thumb">
        #   … <h3><a href="詳情">標題</a></h3> … <div class="meta">2026/05/27<span class="date">… Views</span></div>
        # 注意：<img> 的 src 是 1px 佔位圖，真海報在 data-original；Wayback 快照會改寫連結，須還原
        videos = []
        for block in re.split(r'<div class="post">', html_text)[1:]:
            tm = re.search(r'<h3[^>]*>.*?<a[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', block, re.S)
            if not tm:
                continue
            href = tm.group(1)
            name = html.unescape(re.sub(r'<[^>]+>', '', tm.group(2))).strip()
            # 海報：優先 data-original，否則 src（排除 base64 佔位圖）
            pic = ''
            pm = re.search(r'<img[^>]*data-original=["\']([^"\']+)["\']', block)
            if pm:
                pic = pm.group(1)
            else:
                sm = re.search(r'<img[^>]*src=["\']([^"\']+)["\']', block)
                if sm and not sm.group(1).startswith('data:'):
                    pic = sm.group(1)
            # 日期：<div class="meta">2026/05/27<span ...
            dm = re.search(r'<div class="meta">\s*(\d{4}/\d{2}/\d{2})', block)
            remarks = dm.group(1).strip() if dm else ''
            if href and name:
                # 還原 Wayback 改寫的連結（正式站不會有，留作防護）
                href = re.sub(r'^https?://web\.archive\.org/web/\d+/', '', href)
                pic = re.sub(r'^https?://web\.archive\.org/web/\d+(?:im_)?/', '', pic)
                if href.startswith('/'):
                    href = self.host + href
                if pic.startswith('/'):
                    pic = self.host + pic
                videos.append({'vod_id': href, 'vod_name': name, 'vod_pic': pic, 'vod_remarks': remarks})
        return videos

    def _get_total_pages(self, html_text):
        # 分頁列有尾頁連結（如 /category/censored-jav/page/6167），取最大頁碼即總頁數
        nums = [int(n) for n in re.findall(r'/page/(\d+)', html_text)]
        return max(nums) if nums else 0

    def _fetch_list_page(self, path, pg):
        html_text = self._get(self.base + '/' + path + '/page/' + str(pg))
        videos = self._parse_list(html_text)
        total = self._get_total_pages(html_text)
        if total:
            self._page_totals[path] = total
        return videos, total

    def isVideoFormat(self, url):
        return bool(re.search(r'\.(m3u8|mp4|flv|avi|mkv|ts)(\?|$)', url, re.I))

    def manualVideoCheck(self):
        return False

    def homeContent(self, filter):
        classes = [{'type_id': s, 'type_name': n} for s, n in self.cats]
        sort_filter = [{'key': 'sort', 'name': '排序', 'value': [
            {'n': '由新到舊', 'v': 'desc'},
            {'n': '由舊到新', 'v': 'asc'},
        ]}]
        filters = {s: sort_filter for s, _ in self.cats}
        return {'class': classes, 'filters': filters, 'list': []}

    def homeVideoContent(self):
        html_text = self._get(self.base + '/')
        return {'list': self._parse_list(html_text)}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg) if pg else 1
        sort = 'desc'
        if isinstance(extend, dict):
            sort = extend.get('sort', 'desc') or 'desc'
        if sort == 'asc':
            # 由舊到新：以總頁數倒推，asc 第 pg 頁 = 站方第 (total - pg + 1) 頁
            total = self._page_totals.get(tid, 0)
            if not total:
                # 未知總頁數：先抓第 1 頁讀分頁列
                _, total = self._fetch_list_page(tid, 1)
            if total:
                target = total - pg + 1
                if target < 1:
                    target = 1
                videos, _ = self._fetch_list_page(tid, target)
                return {'list': videos, 'page': pg, 'pagecount': total, 'limit': 24, 'total': total * 24}
            # 讀唔到總頁數：退而求其次，將本頁倒序
            videos, _ = self._fetch_list_page(tid, pg)
            videos.reverse()
            return {'list': videos, 'page': pg, 'pagecount': pg + 1 if videos else pg, 'limit': 24, 'total': 99999}
        videos, total = self._fetch_list_page(tid, pg)
        pagecount = total if total else (pg + 1 if videos else pg)
        return {'list': videos, 'page': pg, 'pagecount': pagecount, 'limit': 24, 'total': (total * 24 if total else 99999)}

    def detailContent(self, ids):
        url = ids[0] if isinstance(ids, list) else ids
        html_text = self._get(url)

        def og(prop):
            m = re.search(r'<meta[^>]+property="' + prop + r'"[^>]+content="([^"]*)"', html_text)
            return html.unescape(m.group(1)).strip() if m else ''

        name = og('og:title')
        pic = og('og:image')
        desc = og('og:description')
        if not name:
            hm = re.search(r'<h1[^>]*>(.*?)</h1>', html_text, re.S)
            if hm:
                name = html.unescape(re.sub(r'<[^>]+>', '', hm.group(1))).strip()
        if not name:
            tm = re.search(r'<title>([^<]*)</title>', html_text)
            if tm:
                name = html.unescape(tm.group(1)).strip()
        if not pic:
            pm = re.search(r'<img[^>]*data-original=["\']([^"\']+)["\']', html_text)
            if pm:
                pic = pm.group(1)
        if not desc:
            mm = re.search(r'<meta[^>]+name="description"[^>]+content="([^"]*)"', html_text)
            if mm:
                desc = html.unescape(mm.group(1)).strip()
        vod = {
            'vod_id': url,
            'vod_name': name or '未知',
            'vod_pic': pic,
            'vod_content': desc,
            'vod_remarks': '',
            'vod_play_from': '在线播放',
            'vod_play_url': '播放$' + url,
        }
        return {'list': [vod]}

    def searchContent(self, key, quick, pg="1"):
        pg = int(pg) if pg else 1
        if pg == 1:
            html_text = self._get(self.base + '/?s=' + quote(key))
        else:
            html_text = self._get(self.base + '/page/' + str(pg) + '/?s=' + quote(key))
        videos = self._parse_list(html_text)
        return {'list': videos, 'page': pg}

    def playerContent(self, flag, id, vipFlags):
        # 詳情頁播放器結構未能確認（Cloudflare 擋住）；
        # 用嗅探（parse 1，不帶 jx）讓 FongMi 以 WebView 載入詳情頁並嗅探影片請求。
        return {
            'parse': 1,
            'url': id,
            'header': {
                'Referer': self.base + '/',
                'User-Agent': self.ua,
            },
            'playUrl': '',
        }

    def localProxy(self, param):
        return None
