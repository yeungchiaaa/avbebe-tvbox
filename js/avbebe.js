// Avbebe - TVBox drpy 規則
// 站點：https://avbebe.com（WordPress + Elementor，公開可讀，無登入牆）
// 驗證方式：2026-11-28 以 drpy2 3.9.52 實機跑過分類 / 搜尋 / 詳情 / 播放
// 播放來源：
//   - 動畫類：Flowplayer data-item 內的 https://52cute.com/acg/watch/{文章ID}-480/playlist.m3u8
//   - AI / 華語類：content 內多集 <iframe src="https://play.52cute.com/e/{代碼}">
//     （第1/2/3集），由 TVBox 嗅探播放；lazy 會先把 \/ 還原成 /

var rule = {
    title: 'Avbebe',
    host: 'https://avbebe.com',
    url: '/archives/category/fyclass/page/fypage',
    searchUrl: '/page/fypage?s=**',
    searchable: 1,
    quickSearch: 1,
    filterable: 0,
    headers: {
        'User-Agent': 'MOBILE_UA'
    },
    timeout: 5000,
    // 分類 ID 以站內導覽為準；class_url 為 URL 編碼後的分類 slug
    class_name: '新番&動畫卡通&3D動畫&泡麵番&高清中字&馬賽克破解&高清素人&華語AV&華語AI長劇&華語AI短劇',
    class_url: 'new&h%E5%8B%95%E7%95%AB%E5%BD%B1%E7%89%87&3d%E5%8B%95%E7%95%AB&%e6%b3%a1%e9%ba%b5%e7%95%aa&%e9%ab%98%e6%b8%85%e4%b8%ad%e5%ad%97&%e9%a6%ac%e8%b3%bd%e5%85%8b%e7%a0%b4%e8%a7%a3&%e9%ab%98%e6%b8%85%e7%b4%a0%e4%ba%ba&%e8%8f%af%e8%aa%9eav&%e8%8f%af%e8%aa%9e%e6%88%90%e4%ba%baai-%e9%95%b7%e5%8a%87&%e8%8f%af%e8%aa%9e%e6%88%90%e4%ba%baai-%e7%9f%ad%e5%8a%87',
    limit: 6,
    play_parse: true,
    // 52cute 的 m3u8 有防盜鏈：請求必須帶 Referer: https://avbebe.com/archives/{文章ID} 才回 200，
    // 否則 403。所以播放時把 Referer 一起交給播放器；iframe 集數則維持原樣，由 TVBox 嗅探播放。
    lazy: `js:
        input = input.split(String.fromCharCode(92) + '/').join('/');
        var parts = input.split('watch/');
        if (parts.length > 1) {
            var id = parts[1].split('-')[0];
            input = {parse: 1, jx: 0, url: input, header: {'Referer': 'https://avbebe.com/archives/' + id, 'User-Agent': 'Mozilla/5.0 (Linux; Android 11; Pixel 5) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/90.0.4430.91 Mobile Safari/537.36'}};
        } else if (input.indexOf('play.52cute.com/e/') > -1) {
            input = {parse: 1, jx: 1, url: input, header: {'Referer': 'https://avbebe.com/'}};
        }
    `,
    推荐: 'article.jeg_post;.jeg_post_title a&&Text;.jeg_thumb img&&data-src;.jeg_meta_date a&&Text;.jeg_post_title a&&href',
    // 列表卡片結構（實測 HTML）：
    // article.jeg_post > .jeg_thumb img[data-src=350x250 縮圖]；標題 .jeg_post_title a；日期 .jeg_meta_date a
    // 注意：img 的 src 是 1px 佔位圖，真正縮圖在 data-src，一定要取 data-src
    一级: 'article.jeg_post;.jeg_post_title a&&Text;.jeg_thumb img&&data-src;.jeg_meta_date a&&Text;.jeg_post_title a&&href',
    // 詳情頁：不用 '*' 嗅探，改為明確解析，點開就能直接播
    // 標題/海報/簡介取 og meta；播放來源分兩種：
    //   動畫類：Flowplayer data-item 內的 52cute m3u8（原始 HTML 是 https:\/\/…\/playlist.m3u8，要去掉反斜線）
    //   AI / 華語類：content 內多集 play.52cute.com/e/{代碼} iframe，依 title 的 -N 取集數
    二级: {
        title: 'meta[property=og:title]&&content',
        img: 'meta[property=og:image]&&content',
        desc: 'meta[property=article:published_time]&&content',
        content: 'meta[property=og:description]&&content',
        tabs: `js:
            if (html.indexOf('playlist.m3u8') > -1) { TABS = ['在线播放']; }
            else { TABS = ['选集']; }
        `,
        lists: `js:
            var list = [];
            try {
                var i = html.indexOf('playlist.m3u8');
                if (i > -1) {
                    var s = html.lastIndexOf('https', i);
                    var raw = html.substring(s, i + 13);
                    var url = raw.split(String.fromCharCode(92)).join('');
                    list.push('播放$' + url);
                } else {
                    var chunks = html.split('<iframe');
                    for (var k = 1; k < chunks.length; k++) {
                        var chunk = chunks[k];
                        var marker = 'play.52cute.com/e/';
                        var p = chunk.indexOf(marker);
                        if (p < 0) continue;
                        var code = chunk.substring(p + marker.length).split('"')[0].replace(/[^A-Za-z0-9]/g, '');
                        if (!code) continue;
                        var name = '第' + (list.length + 1) + '集';
                        var t = chunk.indexOf('title="');
                        if (t > -1) {
                            var tt = chunk.substring(t + 7).split('"')[0];
                            var dash = tt.lastIndexOf('-');
                            var num = dash > -1 ? tt.substring(dash + 1).replace(/[^0-9]/g, '') : '';
                            if (num) name = '第' + num + '集';
                        }
                        list.push(name + '$https://play.52cute.com/e/' + code);
                    }
                }
            } catch (e) {}
            LISTS = [list];
        `,
    },
    搜索: 'article.jeg_post;.jeg_post_title a&&Text;.jeg_thumb img&&data-src;.jeg_meta_date a&&Text;.jeg_post_title a&&href',
}
