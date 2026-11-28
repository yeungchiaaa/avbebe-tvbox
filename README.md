# Avbebe TVBox 源

Avbebe.com 的 TVBox（drpy）設定檔，2026-11-28 以 drpy2 3.9.52 實機驗證過。

## 用法

在 TVBox（FongMi 等支援 drpy 的版本）→ 設定 → 配置地址，貼上：

```
https://raw.githubusercontent.com/yeungchiaaa/avbebe-tvbox/main/avbebe.json
```

重新載入後，源列表會出現「Avbebe」。

## 檔案

```
avbebe-tvbox/
├── avbebe.json        # TVBox 設定檔
├── js/
│   └── avbebe.js      # drpy 規則
└── lib/
    └── drpy2.min.js   # drpy 引擎
```

## 已驗證（2026-11-28，drpy2 實機跑過）

- 首頁推薦、10 個分類第 1／2 頁（每頁 36 則）、搜尋
- 詳情頁標題、海報、簡介、播放清單
- 動畫類：直接播 `52cute.com` 的 m3u8，已帶上 `Referer: https://avbebe.com/archives/{文章ID}`（不帶會 403）
- AI／華語類：多集 `play.52cute.com/e/{代碼}`，由 TVBox 內建嗅探播放

分類：新番、動畫卡通、3D動畫、泡麵番、高清中字、馬賽克破解、高清素人、華語AV、華語AI長劇、華語AI短劇，支援搜尋。

## 限制

- 網站無登入牆、無 Cloudflare 驗證；廣告很多，規則只取文章連結，已過濾廣告。
- 漫畫類文章沒有影片，點開會沒有可播集數。
- 網站改版（改 HTML 結構或換播放器）時規則可能失效，到時要再更新 `js/avbebe.js`。
- 僅供個人學習使用。

## T3 原生寫法（推薦）
`js/avbebe-t3.js` 是不依賴 drpy2 引擎的 FongMi/TVBox T3 spider，
只用 FongMi 注入的 `req` 與 `assets://js/lib/cat.js` 的 cheerio，
並 export `__jsEvalReturn()`。設定檔 `avbebe-t3.json` 的 api 直接指到它，
不需要 ext。drpy 版（`avbebe.json` + `lib/drpy2.min.js`）保留作備用。

## Python 版（需先在 App 模組頁安裝 Python 模組）
`py/avbebe.py` 是 FongMi Python spider（`base.spider.Spider`），設定檔 `avbebe-py.json`
的 api 直接指到它。只用 `requests` + 正則解析，不依賴 drpy 或 QuickJS。
