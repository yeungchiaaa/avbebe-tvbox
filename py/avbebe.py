# -*- coding: utf-8 -*-
# Avbebe - FongMi/TVBox Python spider
# 用法：TVBox 配置 sites[].type=3, api 指向本文件 URL（不需要 ext）
# 注意：須先在 App 的「模組」頁安裝 Python 模組，否則 py 爬蟲無法載入
# 站點：https://avbebe.com（WordPress，公開可讀）
# 播放來源：
#   - 動畫類：Flowplayer data-item 內的 https://52cute.com/acg/watch/{文章ID}-480/playlist.m3u8
#     （52cute m3u8 防盜鏈：請求須帶 Referer: https://avbebe.com/archives/{文章ID}）
#   - AI / 華語類：content 內多集 <iframe src="https://play.52cute.com/e/{代碼}">，由 TVBox 嗅探播放
# 排序：列表預設由新到舊；篩選「由舊到新」時以總頁數倒推頁碼
#   （分頁列有尾頁連結，可直接讀出總頁數，如新番類 17 頁），
#   日期顯示在每部片的備註（vod_remarks），即海報左下角的日期
import re
import html
import requests
from urllib.parse import quote
from base.spider import Spider


class Spider(Spider):
    def getName(self):
        return "Avbebe"

    def init(self, extend=""):
        self.host = 'https://avbebe.com'
        self.ua = 'Mozilla/5.0 (Linux; Android 11; Pixel 5) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/90.0.4430.91 Mobile Safari/537.36'
        self.header = {'User-Agent': self.ua, 'Referer': self.host + '/'}
        self.timeout = 20
        self.session = requests.Session()
        self.session.headers.update(self.header)
        self.cats = [
            ('new', '新番'),
            ('h%E5%8B%95%E7%95%AB%E5%BD%B1%E7%89%87', '動畫卡通'),
            ('3d%E5%8B%95%E7%95%AB', '3D動畫'),
            ('%e6%b3%a1%e9%ba%b5%e7%95%aa', '泡麵番'),
            ('%e9%ab%98%e6%b8%85%e4%b8%ad%e5%ad%97', '高清中字'),
            ('%e9%a6%ac%e8%b3%bd%e5%85%8b%e7%a0%b4%e8%a7%a3', '馬賽克破解'),
            ('%e9%ab%98%e6%b8%85%e7%b4%a0%e4%ba%ba', '高清素人'),
            ('%e8%8f%af%e8%aa%9eav', '華語AV'),
            ('%e8%8f%af%e8%aa%9e%e6%88%90%e4%ba%baai-%e9%95%b7%e5%8a%87', '華語AI長劇'),
            ('%e8%8f%af%e8%aa%9e%e6%88%90%e4%ba%baai-%e7%9f%ad%e5%8a%87', '華語AI短劇'),
        ]
        self._page_totals = {}

    def _get(self, url):
        try:
            r = self.session.get(url, timeout=self.timeout)
            r.encoding = 'utf-8'
            return r.text if r.status_code == 200 else ''
        except Exception:
            return ''

    def _full_pic(self, url):
        # WordPress 縮圖 URL 帶 -{寬}x{高} 後綴（如 -350x250.webp），
        # 去掉後綴即原圖，較大較清。後綴須喺副檔名前、數字x數字，
        # 避免誤傷檔名本身含類似字樣嘅情況；無後綴照舊。
        if not url:
            return url
        return re.sub(r'-\d+x\d+(\.[A-Za-z0-9]+)(\?.*)?$', r'\1\2', url)

    def _parse_list(self, html_text):
        videos = []
        for m in re.finditer(r'<article[^>]*class="[^"]*jeg_post[^"]*"[^>]*>(.*?)</article>', html_text, re.S):
            block = m.group(1)
            tm = re.search(r'jeg_post_title[^>]*>\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', block, re.S)
            if not tm:
                continue
            href = tm.group(1)
            name = html.unescape(re.sub(r'<[^>]+>', '', tm.group(2))).strip()
            pm = re.search(r'jeg_thumb[^>]*>.*?<img[^>]*data-src="([^"]+)"', block, re.S)
            pic = self._full_pic(pm.group(1)) if pm else ''
            # 日期：<div class="jeg_meta_date"><a><i class="fa fa-clock-o"></i> 27 11 月, 2026</a></div>
            # <a> 內有 <i> 圖示，須先跳過內層標籤再取日期文字
            dm = re.search(r'jeg_meta_date[^>]*>.*?<a[^>]*>(?:<[^>]+>)*\s*([^<]+)</a>', block, re.S)
            remarks = dm.group(1).strip() if dm else ''
            if href and name:
                videos.append({'vod_id': href, 'vod_name': name, 'vod_pic': pic, 'vod_remarks': remarks, 'land': 1, 'ratio': 1.57})
        return videos

    def _get_total_pages(self, html_text):
        # 分頁列有尾頁連結（如 /page/17），取最大頁碼即總頁數
        nums = [int(n) for n in re.findall(r'/page/(\d+)', html_text)]
        return max(nums) if nums else 0

    def _fetch_list_page(self, tid, pg):
        html_text = self._get(self.host + '/archives/category/' + tid + '/page/' + str(pg))
        videos = self._parse_list(html_text)
        total = self._get_total_pages(html_text)
        if total:
            self._page_totals[tid] = total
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
        html_text = self._get(self.host + '/archives/category/new/page/1')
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
                return {'list': videos, 'page': pg, 'pagecount': total, 'limit': 36, 'total': total * 36}
            # 讀唔到總頁數：退而求其次，將本頁倒序
            videos, _ = self._fetch_list_page(tid, pg)
            videos.reverse()
            return {'list': videos, 'page': pg, 'pagecount': pg + 1 if videos else pg, 'limit': 36, 'total': 999}
        videos, total = self._fetch_list_page(tid, pg)
        pagecount = total if total else (pg + 1 if videos else pg)
        return {'list': videos, 'page': pg, 'pagecount': pagecount, 'limit': 36, 'total': (total * 36 if total else 999)}

    def detailContent(self, ids):
        url = ids[0] if isinstance(ids, list) else ids
        html_text = self._get(url)

        def og(prop):
            m = re.search(r'<meta[^>]+property="' + prop + r'"[^>]+content="([^"]*)"', html_text)
            return html.unescape(m.group(1)).strip() if m else ''

        name = og('og:title')
        pic = self._full_pic(og('og:image'))
        desc = og('og:description')
        remarks = og('article:published_time')
        play_from = ''
        play_url = ''
        i = html_text.find('playlist.m3u8')
        if i > -1:
            s = html_text.rfind('https', 0, i)
            raw = html_text[s:i + 13]
            m3u8 = raw.replace('\\', '')
            play_from = '在线播放'
            play_url = '播放$' + m3u8
        else:
            eps = []
            for cm in re.finditer(r'<iframe[^>]*>', html_text):
                tag = cm.group(0)
                sm = re.search(r'play\.52cute\.com/e/([A-Za-z0-9]+)', tag)
                if not sm:
                    continue
                code = sm.group(1)
                ep_name = '第' + str(len(eps) + 1) + '集'
                tm = re.search(r'title="([^"]*)"', tag)
                if tm:
                    tt = tm.group(1)
                    dash = tt.rfind('-')
                    num = re.sub(r'[^0-9]', '', tt[dash + 1:]) if dash > -1 else ''
                    if num:
                        ep_name = '第' + num + '集'
                eps.append(ep_name + '$https://play.52cute.com/e/' + code)
            play_from = '选集'
            play_url = '#'.join(eps)
        vod = {
            'vod_id': url,
            'vod_name': name or '未知',
            'vod_pic': pic,
            'vod_content': desc,
            'vod_remarks': remarks,
            'vod_play_from': play_from,
            'vod_play_url': play_url,
        }
        return {'list': [vod]}

    def searchContent(self, key, quick, pg="1"):
        pg = int(pg) if pg else 1
        html_text = self._get(self.host + '/page/' + str(pg) + '?s=' + quote(key))
        videos = self._parse_list(html_text)
        return {'list': videos, 'page': pg}

    def _refresh_playlist(self, iframe_url):
        # iframe 影片：抓 data-refresh-credential + data-playback-host，
        # POST https://play.52cute.com/refresh 換一條新的可播 m3u8。
        # 注意：新連結綁定請求來源 IP，須由用家裝置（FongMi）即時呼叫才有效。
        try:
            page = self._get(iframe_url)
            cm = re.search(r'data-refresh-credential="([^"]+)"', page)
            hm = re.search(r'data-playback-host="([^"]+)"', page)
            if not cm or not hm:
                return ''
            headers = {
                'Content-Type': 'application/json',
                'Accept': '*/*',
                'Accept-Language': 'en-US,en;q=0.9',
                'Origin': 'https://play.52cute.com',
                'Referer': iframe_url,
                'Sec-Fetch-Dest': 'empty',
                'Sec-Fetch-Mode': 'cors',
                'Sec-Fetch-Site': 'same-origin',
                'User-Agent': self.ua,
            }
            r = self.session.post(
                'https://play.52cute.com/refresh',
                json={'credential': cm.group(1), 'host': hm.group(1), 'host_failed': False},
                headers=headers, timeout=20)
            if r.status_code == 200:
                return r.json().get('playlist', '') or ''
        except Exception:
            pass
        return ''

    def playerContent(self, flag, id, vipFlags):
        if '52cute.com/acg/watch/' in id:
            aid = id.split('watch/')[1].split('-')[0]
            return {
                'parse': 1,
                'url': id,
                'header': {'Referer': self.host + '/archives/' + aid, 'User-Agent': self.ua},
                'playUrl': '',
            }
        # iframe（多集/AI）：先用 /refresh 換直接可播的 m3u8；失敗則退回 Web 解析
        pl = self._refresh_playlist(id)
        if pl:
            return {
                'parse': 1,
                'url': pl,
                'header': {'Referer': id, 'User-Agent': self.ua},
                'playUrl': '',
            }
        return {'parse': 1, 'jx': 1, 'url': id, 'header': {'Referer': self.host + '/'}, 'playUrl': ''}

    def localProxy(self, param):
        return None
