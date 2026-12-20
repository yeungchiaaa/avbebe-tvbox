# -*- coding: utf-8 -*-
# PPP.Porn - FongMi/TVBox Python spider
# 用法：TVBox 配置 sites[].type=3, api 指向本文件 URL（不需要 ext）
# 注意：須先在 App 的「模組」頁安裝 Python 模組，否則 py 爬蟲無法載入
# 站點：https://ppp.porn/（繁中）
# 分類列表：最新上架 /new/、熱門排行 /pp1/hot/、分類 /categories/{slug}/，
#   翻頁加 /{頁}/（每頁 24 部）；分類排序用 ?sort_by=post_date|video_viewed|
#   video_viewed_month|most_favourited
# 搜尋：/search/{關鍵字}/，翻頁加 ?from_videos={頁}
# 詳情：/v/{id}/（部分舊片 id 後帶 slug）
# 播放說明：
#   - 詳情頁 inline script 有 var stream = '...m3u8' 直出 HLS（單一畫質，
#     AES-128 加密分片）；playlist/分片/key 都要手機 UA，缺 UA 回 403，
#     帶 UA+Referer 用 parse 1 播放（同 Avbebe m3u8 做法）
#   - 抓唔到 stream 時退回嗅探（parse 1 載入詳情頁）
# 排序篩選（分類）：新上架 / 觀看(總計) / 觀看(本月) / 收藏量；
#   備註顯示片長 + 觀看數（列表無日期，日期喺詳情頁）
# 限流：403 唔即時重試（避免延長限流）；200 但無列表等 2 秒重試一次
import re
import html
import time
import requests
from urllib.parse import quote
from base.spider import Spider


class Spider(Spider):
    def getName(self):
        return "PPP.Porn"

    def init(self, extend=""):
        self.host = 'https://ppp.porn'
        self.ua = 'Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36'
        self.header = {
            'User-Agent': self.ua,
            'Referer': self.host + '/new/',
            'Accept-Language': 'zh-HK,zh;q=0.9',
        }
        self.timeout = 20
        self.session = requests.Session()
        self.session.headers.update(self.header)
        # (type_id, 名稱, 路徑前綴)；new/hot 為站方專頁，其餘為 /categories/{slug}/
        self.cats = [
            ('new', '最新上架', '/new/'),
            ('hot', '熱門排行', '/pp1/hot/'),
            ('china-av', '中國AV', '/categories/china-av/'),
            ('japan-producer', '日本片商', '/categories/japan-producer/'),
            ('amateur', '素人自拍', '/categories/amateur/'),
            ('china', '中國', '/categories/china/'),
            ('taiwan', '台灣', '/categories/taiwan/'),
            ('japan', '日本', '/categories/japan/'),
            ('se-asia', '東南亞', '/categories/se-asia/'),
            ('korea', '韓國', '/categories/korea/'),
            ('hongkong', '香港', '/categories/hongkong/'),
            ('cosplay', 'Cosplay', '/categories/cosplay/'),
            ('streamer', '主播', '/categories/streamer/'),
            ('first-person-pov', '主觀視角', '/categories/first-person-pov/'),
            ('bdsm', '凌辱', '/categories/bdsm/'),
            ('drama', '劇情', '/categories/drama/'),
            ('threesome', '多P', '/categories/threesome/'),
            ('91-tanhua', '探花', '/categories/91-tanhua/'),
            ('released', '流出', '/categories/released/'),
            ('uncensored', '無碼', '/categories/uncensored/'),
            ('lesbian', '百合', '/categories/lesbian/'),
            ('exhibitionists', '野外露出', '/categories/exhibitionists/'),
            ('office-lady', 'OL', '/categories/office-lady/'),
            ('acg', '動漫', '/categories/acg/'),
            ('costume', '古裝', '/categories/costume/'),
            ('maid', '女僕', '/categories/maid/'),
            ('student', '學生', '/categories/student/'),
            ('cheongsam', '旗袍', '/categories/cheongsam/'),
            ('kemonomimi', '獸耳', '/categories/kemonomimi/'),
            ('yoga-pants', '瑜伽褲', '/categories/yoga-pants/'),
            ('dolfin-shorts', '真理褲', '/categories/dolfin-shorts/'),
            ('flight-attendant', '空姐', '/categories/flight-attendant/'),
            ('pantyhose', '絲襪', '/categories/pantyhose/'),
            ('nurse', '護士', '/categories/nurse/'),
            ('knee-socks', '過膝襪', '/categories/knee-socks/'),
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

    def _parse_list(self, html_text):
        videos = []
        seen = set()
        # 卡片：<a href=".../v/{id}/"><img data-src="海報" alt="標題">
        #       <figcaption class="card-video__duration">片長</figcaption>
        #       ... <span class="num">觀看數</span> 觀看
        pattern = re.compile(
            r'<a href="(https://ppp\.porn/v/[^"]+/)"\s*>\s*'
            r'<img[^>]+data-src="([^"]+)"[^>]+alt="([^"]*)"[^>]*/>\s*'
            r'<figcaption class="card-video__duration">([^<]*)</figcaption>'
            r'.*?<span class="num">([^<]*)</span>\s*觀看',
            re.S)
        for m in pattern.finditer(html_text):
            url, pic, name, dur, views = m.groups()
            if url in seen:
                continue
            seen.add(url)
            name = html.unescape(name).strip()
            if not name:
                continue
            remarks = dur.strip()
            if views.strip():
                remarks = (remarks + ' ' + views.strip() + '觀看').strip()
            videos.append({
                'vod_id': url,
                'vod_name': name,
                'vod_pic': html.unescape(pic),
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
        classes = [{'type_id': s, 'type_name': n} for s, n, _ in self.cats]
        sort_filter = [{'key': 'sort', 'name': '排序', 'value': [
            {'n': '新上架', 'v': 'post_date'},
            {'n': '觀看(總計)', 'v': 'video_viewed'},
            {'n': '觀看(本月)', 'v': 'video_viewed_month'},
            {'n': '收藏量', 'v': 'most_favourited'},
        ]}]
        # new/hot 係站方專頁，sort_by 無效，唔俾篩選
        filters = {s: sort_filter for s, _, _ in self.cats
                   if s not in ('new', 'hot')}
        return {'class': classes, 'filters': filters, 'list': []}

    def homeVideoContent(self):
        return {'list': self._fetch_videos(self.host + '/new/')}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg) if pg else 1
        path = '/categories/' + tid + '/'
        for s, _, p in self.cats:
            if s == tid:
                path = p
                break
        url = self.host + path
        if pg > 1:
            url += str(pg) + '/'
        sort = 'post_date'
        if isinstance(extend, dict):
            sort = extend.get('sort', 'post_date') or 'post_date'
        if tid not in ('new', 'hot') and sort != 'post_date':
            url += '?sort_by=' + sort
        videos = self._fetch_videos(url)
        pagecount = pg + 1 if videos else pg
        return {'list': videos, 'page': pg, 'pagecount': pagecount,
                'limit': 24, 'total': 999999}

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
        dm = re.search(r'property="video:release_date" content="(\d{4}-\d{2}-\d{2})', html_text)
        if dm:
            remarks = dm.group(1)
        durm = re.search(r'property="video:duration" content="(\d+)"', html_text)
        if durm:
            sec = int(durm.group(1))
            dur = '%d:%02d' % (sec // 60, sec % 60)
            remarks = (remarks + ' ' + dur).strip()

        tags = re.findall(r'property="video:tag" content="([^"]*)"', html_text)
        content = ' / '.join(html.unescape(t) for t in tags)

        vod = {
            'vod_id': url,
            'vod_name': name or '未知',
            'vod_pic': pic,
            'vod_content': content,
            'vod_remarks': remarks,
            'vod_play_from': 'PPP',
            'vod_play_url': '播放$' + url,
        }
        return {'list': [vod]}

    def searchContent(self, key, quick, pg="1"):
        pg = int(pg) if pg else 1
        kw = quote(key.strip(), safe='')
        url = self.host + '/search/' + kw + '/'
        if pg > 1:
            url += '?from_videos=' + str(pg)
        videos = self._fetch_videos(url)
        return {'list': videos, 'page': pg,
                'pagecount': pg + 1 if videos else pg,
                'limit': 24, 'total': 999999}

    def playerContent(self, flag, id, vipFlags):
        url = id
        html_text = self._get(url)
        stream = ''
        sm = re.search(r"var stream\s*=\s*'([^']+\.m3u8[^']*)'", html_text)
        if sm:
            stream = html.unescape(sm.group(1))
        if not stream and getattr(self, '_last_status', 0) == 200:
            # 可能撞正輕量版頁面，等 2 秒重抓一次（403 限流唔即時重試）
            time.sleep(2)
            html_text = self._get(url)
            sm = re.search(r"var stream\s*=\s*'([^']+\.m3u8[^']*)'", html_text)
            if sm:
                stream = html.unescape(sm.group(1))
        # m3u8 playlist/分片/key 要手機 UA（缺 UA 403），帶 UA+Referer
        header = {'Referer': url, 'User-Agent': self.ua}
        if stream:
            return {'parse': 1, 'url': stream, 'header': header, 'playUrl': ''}
        # 抓唔到直鏈：退回嗅探詳情頁
        return {'parse': 1, 'url': url, 'header': header, 'playUrl': ''}

    def localProxy(self, param):
        return None
