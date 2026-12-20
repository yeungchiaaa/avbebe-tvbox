# -*- coding: utf-8 -*-
# xHamster - FongMi/TVBox Python spider
# 用法：TVBox 配置 sites[].type=3, api 指向本文件 URL（不需要 ext）
# 注意：須先在 App 的「模組」頁安裝 Python 模組，否則 py 爬蟲無法載入
# 站點：https://zh.xhamster.com/（中文版）
# 分類列表：/categories/{slug}（趨勢）/ /categories/{slug}/newest（最新），翻頁加 /{頁}
# 搜尋：/search/{關鍵字}?page={頁}
# 詳情：/videos/xh{ID}（短連結，會轉址到完整 slug）
# 列表資料：頁面 window.initials JSON 內的 videoThumbProps（每頁約 46 部，
#   含標題、海報、片長、上傳時間）
# 播放說明：
#   - 詳情頁 <video> 標籤有直出 mp4（480p h264，連結綁定請求 IP；
#     爬蟲同播放器同在手機，IP 一致，可直接播放）->「流暢」線路，parse 0
#   - 詳情頁另有 HLS m3u8（AV1，多畫質至 1080p）->「高清」線路，parse 1 帶頭
#     （舊手機無 AV1 硬解，可能窒；播唔順就用流暢線路）
#   - 兩者都抓唔到時退回嗅探（parse 1 載入詳情頁）
# 排序篩選：趨勢（featured）/ 最新（added）；備註顯示日期 + 片長
# 注意：部分分類（uncensored/cartoon/pov/mom/bbw/pmv 等）在此地區回傳空頁，
#   已剔除，只保留驗證可用的分類
import re
import html
import json
import datetime
import time
import requests
from urllib.parse import quote
from base.spider import Spider


class Spider(Spider):
    def getName(self):
        return "xHamster"

    def init(self, extend=""):
        self.host = 'https://zh.xhamster.com'
        self.ua = 'Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36'
        self.header = {
            'User-Agent': self.ua,
            'Referer': self.host + '/',
            'Accept-Language': 'zh-HK,zh;q=0.9',
        }
        self.timeout = 20
        self.session = requests.Session()
        self.session.headers.update(self.header)
        self.cats = [
            ('asian', '亞洲'),
            ('jav', 'JAV'),
            ('amateur', '素人'),
            ('hentai', 'H動畫'),
            ('homemade', '自拍'),
            ('mature', '成熟'),
            ('compilation', '合集'),
            ('creampie', '中出'),
            ('lesbian', '女同'),
            ('caption', '字幕'),
            ('story', '劇情'),
            ('3d', '3D'),
            ('american', '美國'),
            ('anal', '肛交'),
            ('webcam', '網絡攝影'),
            ('close-up', '特寫'),
            ('vintage', '復古'),
            ('retro', '懷舊'),
            ('funny', '搞笑'),
            ('granny', '奶奶'),
            ('pornstar', '明星'),
            ('softcore', '軟調'),
            ('erotica', '情色'),
            ('gonzo', 'Gonzo'),
            ('18-year-old', '18歲'),
            ('show', '表演'),
            ('interactive', '互動'),
            ('behind-the-scenes', '幕後花絮'),
        ]

    def _get(self, url):
        self._last_status = 0
        try:
            r = self.session.get(url, timeout=self.timeout)
            self._last_status = r.status_code
            r.encoding = 'utf-8'
            return r.text if r.status_code == 200 else ''
        except Exception:
            return ''

    def _initials(self, html_text):
        idx = html_text.find('window.initials=')
        if idx < 0:
            return None
        try:
            data, _ = json.JSONDecoder().raw_decode(html_text[idx + len('window.initials='):])
            return data
        except Exception:
            return None

    def _find_videos(self, data):
        # 遞迴搵 videoThumbProps / videoListProps 列表（取最長嗰個）
        best = []

        def walk(obj):
            nonlocal best
            if isinstance(obj, dict):
                for key in ('videoThumbProps', 'videoListProps'):
                    v = obj.get(key)
                    if isinstance(v, list) and v and isinstance(v[0], dict) and 'pageURL' in v[0]:
                        if len(v) > len(best):
                            best = v
                for v in obj.values():
                    walk(v)
            elif isinstance(obj, list):
                for v in obj:
                    walk(v)

        if data:
            walk(data)
        return best

    def _fmt_duration(self, sec):
        try:
            sec = int(sec)
        except Exception:
            return ''
        h, rem = divmod(sec, 3600)
        m, s = divmod(rem, 60)
        if h:
            return '%d:%02d:%02d' % (h, m, s)
        return '%d:%02d' % (m, s)

    def _parse_list(self, html_text):
        videos = []
        data = self._initials(html_text)
        for item in self._find_videos(data):
            url = item.get('pageURL') or ''
            name = html.unescape((item.get('title') or '').strip())
            if not url or not name:
                continue
            if url.startswith('/'):
                url = self.host + url
            pic = item.get('imageURL') or item.get('thumbURL') or ''
            remarks = ''
            created = item.get('created')
            if created:
                try:
                    remarks = datetime.datetime.fromtimestamp(int(created)).strftime('%Y-%m-%d')
                except Exception:
                    remarks = ''
            dur = self._fmt_duration(item.get('duration'))
            if dur:
                remarks = (remarks + ' ' + dur).strip()
            videos.append({
                'vod_id': url,
                'vod_name': name,
                'vod_pic': pic,
                'vod_remarks': remarks,
                'land': 1,
                'ratio': 1.57,
            })
        return videos

    def _fetch_videos(self, url):
        # 輕量版頁面（200 但無列表）等 2 秒重試一次；
        # 403 係短暫限流，即時重試只會延長限流，直接回空，等用戶稍後再入
        videos = self._parse_list(self._get(url))
        if not videos and getattr(self, '_last_status', 0) == 200:
            time.sleep(2)
            videos = self._parse_list(self._get(url))
        return videos

    def isVideoFormat(self, url):
        return bool(re.search(r'\.(m3u8|mp4|flv|avi|mkv|ts)(\?|$)', url, re.I))

    def manualVideoCheck(self):
        return False

    def homeContent(self, filter):
        classes = [{'type_id': s, 'type_name': n} for s, n in self.cats]
        sort_filter = [{'key': 'sort', 'name': '排序', 'value': [
            {'n': '趨勢', 'v': 'featured'},
            {'n': '最新', 'v': 'newest'},
        ]}]
        filters = {s: sort_filter for s, _ in self.cats}
        return {'class': classes, 'filters': filters, 'list': []}

    def homeVideoContent(self):
        return {'list': self._fetch_videos(self.host + '/')}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg) if pg else 1
        sort = 'featured'
        if isinstance(extend, dict):
            sort = extend.get('sort', 'featured') or 'featured'
        url = self.host + '/categories/' + tid
        if sort == 'newest':
            url += '/newest'
        if pg > 1:
            url += '/' + str(pg)
        videos = self._fetch_videos(url)
        pagecount = pg + 1 if videos else pg
        return {'list': videos, 'page': pg, 'pagecount': pagecount, 'limit': 46, 'total': 999999}

    def detailContent(self, ids):
        url = ids[0] if isinstance(ids, list) else ids
        html_text = self._get(url)

        name = ''
        nm = re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]*)"', html_text)
        if nm:
            name = html.unescape(nm.group(1)).strip()
        if not name:
            tm = re.search(r'<title[^>]*>([^<]*)</title>', html_text)
            if tm:
                name = html.unescape(tm.group(1)).strip()

        pic = ''
        pm = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]*)"', html_text)
        if pm:
            pic = html.unescape(pm.group(1)).strip()

        remarks = ''
        data = self._initials(html_text)
        if data:
            model = data.get('videoModel') or {}
            dur = self._fmt_duration(model.get('duration'))
            if dur:
                remarks = dur

        vod = {
            'vod_id': url,
            'vod_name': name or '未知',
            'vod_pic': pic,
            'vod_content': '',
            'vod_remarks': remarks,
            'vod_play_from': '流暢$$$高清',
            'vod_play_url': '播放$mp4|' + url + '$$$播放$hls|' + url,
        }
        return {'list': [vod]}

    def searchContent(self, key, quick, pg="1"):
        pg = int(pg) if pg else 1
        kw = quote(key.strip().replace(' ', '+'), safe='+')
        url = self.host + '/search/' + kw
        if pg > 1:
            url += '?page=' + str(pg)
        videos = self._fetch_videos(url)
        return {'list': videos, 'page': pg, 'pagecount': pg + 1 if videos else pg, 'limit': 46, 'total': 999999}

    def playerContent(self, flag, id, vipFlags):
        kind = 'mp4'
        url = id
        if '|' in id:
            kind, url = id.split('|', 1)
        html_text = self._get(url)

        mp4 = ''
        mm = re.search(r'<video[^>]+src="(https://video[^"]+\.mp4)"', html_text)
        if mm:
            mp4 = html.unescape(mm.group(1))
        if not mp4:
            mm = re.search(r'(https://video\d+\.xhcdn\.com/[^"\']+\.h264\.mp4)', html_text)
            if mm:
                mp4 = html.unescape(mm.group(1))

        m3u8 = ''
        hm = re.search(r'(https://video-nss[^"\']+\.m3u8)', html_text)
        if hm:
            m3u8 = html.unescape(hm.group(1))

        if not mp4 and not m3u8 and getattr(self, '_last_status', 0) == 200:
            # 可能撞正輕量版頁面，等 2 秒重抓一次（403 限流唔即時重試）
            time.sleep(2)
            html_text = self._get(url)
            mm = re.search(r'<video[^>]+src="(https://video[^"]+\.mp4)"', html_text)
            if mm:
                mp4 = html.unescape(mm.group(1))
            hm = re.search(r'(https://video-nss[^"\']+\.m3u8)', html_text)
            if hm:
                m3u8 = html.unescape(hm.group(1))

        header = {'Referer': self.host + '/', 'User-Agent': self.ua}
        if kind == 'hls' and m3u8:
            # AV1 HLS：parse 1 帶頭（同 Avbebe m3u8 做法）
            return {'parse': 1, 'url': m3u8, 'header': header, 'playUrl': ''}
        if mp4:
            # 直出 mp4（480p h264，綁定手機 IP）：parse 0 直接播放
            return {'parse': 0, 'url': mp4, 'header': header, 'playUrl': ''}
        if m3u8:
            return {'parse': 1, 'url': m3u8, 'header': header, 'playUrl': ''}
        # 抓唔到直鏈：退回嗅探詳情頁
        return {'parse': 1, 'url': url, 'header': header, 'playUrl': ''}

    def localProxy(self, param):
        return None
