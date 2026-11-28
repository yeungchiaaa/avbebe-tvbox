// Avbebe - FongMi/TVBox T3 JS spider（原生寫法，不用 drpy2 引擎）
// 用法：TVBox 配置 sites[].type=3, api 指向本文件 URL，不需要 ext
// 寫法依據：FongMi 5.5.6 真機測試（jiusanzhou/site2source）— loader 只注入 req，
// cheerio 需從 'assets://js/lib/cat.js' import；log()/print()/pdfh 在 FongMi 不存在，
// 必須 export __jsEvalReturn()，缺了它 Spider.init 會 NPE。
// 站點：https://avbebe.com（WordPress，公開可讀）
// 播放來源：
//   - 動畫類：Flowplayer data-item 內的 https://52cute.com/acg/watch/{文章ID}-480/playlist.m3u8
//     （52cute m3u8 防盜鏈：請求須帶 Referer: https://avbebe.com/archives/{文章ID}）
//   - AI / 華語類：content 內多集 <iframe src="https://play.52cute.com/e/{代碼}">，由 TVBox 嗅探播放

import * as cheerio from 'assets://js/lib/cat.js';

var HOST = 'https://avbebe.com';
var UA = 'Mozilla/5.0 (Linux; Android 11; Pixel 5) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/90.0.4430.91 Mobile Safari/537.36';

var CATS = [
  { type_id: 'new', type_name: '新番' },
  { type_id: 'h%E5%8B%95%E7%95%AB%E5%BD%B1%E7%89%87', type_name: '動畫卡通' },
  { type_id: '3d%E5%8B%95%E7%95%AB', type_name: '3D動畫' },
  { type_id: '%e6%b3%a1%e9%ba%b5%e7%95%aa', type_name: '泡麵番' },
  { type_id: '%e9%ab%98%e6%b8%85%e4%b8%ad%e5%ad%97', type_name: '高清中字' },
  { type_id: '%e9%a6%ac%e8%b3%bd%e5%85%8b%e7%a0%b4%e8%a7%a3', type_name: '馬賽克破解' },
  { type_id: '%e9%ab%98%e6%b8%85%e7%b4%a0%e4%ba%ba', type_name: '高清素人' },
  { type_id: '%e8%8f%af%e8%aa%9eav', type_name: '華語AV' },
  { type_id: '%e8%8f%af%e8%aa%9e%e6%88%90%e4%ba%baai-%e9%95%b7%e5%8a%87', type_name: '華語AI長劇' },
  { type_id: '%e8%8f%af%e8%aa%9e%e6%88%90%e4%ba%baai-%e7%9f%ad%e5%8a%87', type_name: '華語AI短劇' }
];

function init(cfg) {
  console.log('[avbebe] init');
}

function reqHtml(url) {
  return req(url, { headers: { 'User-Agent': UA, 'Referer': HOST + '/' } }).content;
}

function parseList(html) {
  var vods = [];
  try {
    var $ = cheerio.load(html);
    $('article.jeg_post').each(function (i, el) {
      var $el = $(el);
      var $a = $el.find('.jeg_post_title a').first();
      var href = $a.attr('href') || '';
      var name = ($a.text() || '').trim();
      if (!href || !name) return;
      var pic = $el.find('.jeg_thumb img').first().attr('data-src') || $el.find('.jeg_thumb img').first().attr('src') || '';
      var remarks = ($el.find('.jeg_meta_date a').first().text() || '').trim();
      vods.push({ vod_id: href, vod_name: name, vod_pic: pic, vod_remarks: remarks });
    });
  } catch (e) {
    console.log('[avbebe] parseList 失败: ' + e.message);
  }
  return vods;
}

function home(filter) {
  var classes = [];
  for (var i = 0; i < CATS.length; i++) {
    classes.push({ type_id: CATS[i].type_id, type_name: CATS[i].type_name });
  }
  return JSON.stringify({ class: classes });
}

function homeVod() {
  var vods = [];
  try {
    vods = parseList(reqHtml(HOST + '/archives/category/new/page/1'));
  } catch (e) {
    console.log('[avbebe] homeVod 失败: ' + e.message);
  }
  return JSON.stringify({ list: vods });
}

function category(tid, pg, filter, extend) {
  if (!pg) pg = 1;
  var vods = [];
  try {
    vods = parseList(reqHtml(HOST + '/archives/category/' + tid + '/page/' + pg));
  } catch (e) {
    console.log('[avbebe] category 失败: ' + e.message);
  }
  return JSON.stringify({ list: vods, page: pg, pagecount: vods.length ? pg + 1 : pg, limit: 36, total: 999 });
}

function detail(id) {
  var url = id;
  var name = '', pic = '', desc = '', remarks = '';
  var playFrom = '', playUrl = '';
  try {
    var html = reqHtml(url);
    var $ = cheerio.load(html);
    name = ($('meta[property="og:title"]').attr('content') || '').trim();
    pic = $('meta[property="og:image"]').attr('content') || '';
    desc = ($('meta[property="og:description"]').attr('content') || '').trim();
    remarks = $('meta[property="article:published_time"]').attr('content') || '';
    var i = html.indexOf('playlist.m3u8');
    if (i > -1) {
      var s = html.lastIndexOf('https', i);
      var raw = html.substring(s, i + 13);
      var m3u8 = raw.split(String.fromCharCode(92)).join('');
      playFrom = '在线播放';
      playUrl = '播放$' + m3u8;
    } else {
      var list = [];
      var chunks = html.split('<iframe');
      for (var k = 1; k < chunks.length; k++) {
        var chunk = chunks[k];
        var marker = 'play.52cute.com/e/';
        var p = chunk.indexOf(marker);
        if (p < 0) continue;
        var code = chunk.substring(p + marker.length).split('"')[0].replace(/[^A-Za-z0-9]/g, '');
        if (!code) continue;
        var epName = '第' + (list.length + 1) + '集';
        var t = chunk.indexOf('title="');
        if (t > -1) {
          var tt = chunk.substring(t + 7).split('"')[0];
          var dash = tt.lastIndexOf('-');
          var num = dash > -1 ? tt.substring(dash + 1).replace(/[^0-9]/g, '') : '';
          if (num) epName = '第' + num + '集';
        }
        list.push(epName + '$https://play.52cute.com/e/' + code);
      }
      playFrom = '选集';
      playUrl = list.join('#');
    }
  } catch (e) {
    console.log('[avbebe] detail 失败: ' + e.message);
  }
  var vod = {
    vod_id: id,
    vod_name: name || '未知',
    vod_pic: pic,
    vod_content: desc,
    vod_remarks: remarks,
    vod_play_from: playFrom,
    vod_play_url: playUrl
  };
  return JSON.stringify({ list: [vod] });
}

function search(wd, quick, pg) {
  if (!pg) pg = 1;
  var vods = [];
  try {
    vods = parseList(reqHtml(HOST + '/page/' + pg + '?s=' + encodeURIComponent(wd)));
  } catch (e) {
    console.log('[avbebe] search 失败: ' + e.message);
  }
  return JSON.stringify({ list: vods, page: pg, pagecount: vods.length ? pg + 1 : pg });
}

function play(flag, id, flags) {
  if (id.indexOf('52cute.com/acg/watch/') > -1) {
    var parts = id.split('watch/');
    var aid = parts[1].split('-')[0];
    return JSON.stringify({ parse: 1, url: id, header: { 'Referer': HOST + '/archives/' + aid, 'User-Agent': UA } });
  }
  return JSON.stringify({ parse: 1, jx: 1, url: id, header: { 'Referer': HOST + '/' } });
}

function isVideoFormat(url) {
  return /\.(m3u8|mp4|flv|avi|mkv|ts)(\?|$)/i.test(url);
}

function manualVideoCheck() { return false; }

// FongMi 的 QuickJS 只认这个导出。缺了它 Spider.init 会 NPE。
export function __jsEvalReturn() {
  return {
    init: init,
    home: home,
    homeVod: homeVod,
    category: category,
    detail: detail,
    play: play,
    search: search,
    isVideoFormat: isVideoFormat,
    manualVideoCheck: manualVideoCheck
  };
}
