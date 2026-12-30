<p align="center">
  <img src="runtime/workspace/assets/brand/creative-second-brain-nebula-logo-v4.png" width="132" alt="創造型第二大腦：星環連結知識節點">
</p>

<h1 align="center">創造型第二大腦</h1>
<p align="center"><strong>CREATIVE 2ND BRAIN</strong></p>
<p align="center">你的材料，你的第二大腦。<br>仰望知識的星空，讓想法相遇。</p>
<p align="center">把文章、文字和圖片交給 AI，整理成你自己的知識庫。<br>之後可以問、可以想、可以寫。</p>
<p align="center"><sub>Adam Chan 作品｜AI 生活策展人｜<a href="https://ko-fi.com/adamchanadam">Ko-fi</a></sub></p>
<p align="center"><sub>A personal knowledge base for Obsidian, run by your own Claude Code, Codex or Google Antigravity. Interface in Traditional Chinese.</sub></p>

<p align="center">
  <a href="https://github.com/Adamchanadam/creative-second-brain/releases/latest"><img src="https://img.shields.io/github/v/release/Adamchanadam/creative-second-brain?label=%E6%9C%80%E6%96%B0%E7%89%88%E6%9C%AC&color=8b6cf0" alt="最新版本"></a>
  <img src="https://img.shields.io/badge/Windows-%E5%B7%B2%E9%A9%97%E6%94%B6-4c8bf5" alt="Windows 已驗收">
  <img src="https://img.shields.io/badge/AI-Claude%20Code%20%7C%20Codex%20%7C%20Antigravity-d9a441" alt="配合 Claude Code、Codex 或 Antigravity">
</p>

<p align="center"><a href="#features">認識功能</a> · <a href="#install">開始安裝</a> · <a href="#use">日常使用</a> · <a href="#keep">更新與備份</a> · <a href="#notes">使用前要知道</a></p>

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset=".github/media/home.png">
    <img src=".github/media/demo.webp" width="900" alt="示範：在首頁貼上網址，按一下，AI 在背後讀完、分析、檢查並存好；之後問一句，答案附上出處。">
  </picture>
</p>

<p align="center"><sub>貼上網址，按一下，AI 便在背後做完。之後問一句，答案附出處。畫面用示例內容，過程已加快。</sub></p>

你有沒有存下很多文章，真正要用時，卻想不起哪一篇說過甚麼？

交給它，AI 會存好原文、整理重點，再連到你以前存過的東西。下次問一句，它從你自己的材料找答案，附上出處。

**你只管給材料、提問題。安裝和整理由 AI 動手，做不做由你決定。**

<a id="features"></a>
## 可以做甚麼

它要配合能操作你電腦檔案的 AI 工具，例如 Claude Code、Codex 或 Google Antigravity（[各有甚麼分別](#ai)）。筆記用 Obsidian（筆記軟體）閱讀，全部放在你電腦的一個資料夾。

- **存入**：網址、論文、YouTube 字幕、文字、圖片。原文和 AI 的解讀分開放。
- **找回**：問一句，AI 從知識庫找答案並附出處，不改動筆記。
- **想清楚**：比較說法、深入分析，過程存成紀錄。也可以長期研究一個主題，你叫它才會做。
- **做成品**：寫報告、比較或文章，也可以畫資訊圖。成品不會自動存回知識庫。
- **維護**：接續中斷的工作、修復內容、整理目錄、更新版本。

- **首頁**：哪些文章還沒想過、哪些主題有不同意見，一打開就看到。每一頁都能搜尋全部內容。

| 文章頁 | 知識星雲 |
|---|---|
| ![文章頁：重點、來源和資訊圖放在一起](runtime/workspace/assets/brand/creative-second-brain-ui-2.png) | ![知識星雲：星是文章和概念，線是它們的關係](runtime/workspace/assets/brand/creative-second-brain-ui-3.png) |
| 重點、來源和資訊圖放在一起，也能跳到它在星雲的位置。 | 星是文章和概念，線是它們的關係。 |

這兩張截圖來自作者自己的知識庫。剛裝好時，你的知識庫是空的。

例如，你要準備一份「怎樣學得更有效」的報告：先存幾篇學習方法的文章，請 AI 比較共同點與分歧，再用這些材料整理報告。日後讀到新文章，可以回頭看它補充或挑戰了甚麼。

<a id="ai"></a>
### 配合哪個 AI

| AI 工具 | 在首頁按一下，直接做完 | 在 AI 對話用指令 |
|---|---|---|
| Claude Code | 可以 | 可以 |
| Codex | 可以 | 可以 |
| Google Antigravity | 未支援，首頁會提供複製指令 | 可以。存文字和提問已實測，其他操作和安裝未逐項測試 |
| 騰訊 WorkBuddy 等 | 未支援，首頁會提供複製指令 | 可以試，未測試 |

首頁直接叫 AI 時，AI 會在背後自己工作，所以要先確認它只能讀寫指定的資料夾。Antigravity 暫時未能這樣限制，才留在對話裏用。

<a id="install"></a>
## 安裝

1. 下載 [最新正式版本](https://github.com/Adamchanadam/creative-second-brain/releases/latest) 的 `creative-second-brain-版本號.zip`。
2. 把 ZIP 和 [安裝提示文字](install-prompt.txt) 交給你電腦上的 AI 工具。它會檢查電腦、問你幾條問題，然後動手安裝。
3. 照 AI 的提示，在 Obsidian 完成三個小步驟，便拿到自己的首頁。

**已經有 Obsidian 筆記？先告訴 AI。** 目前接不進來，要另開一個新的知識庫，原來的筆記不會被搬動或覆寫。用本工具 1.9.15 或之後版本建立的，可以升級。

下面是每一步的細節。

<details>
<summary><strong>開始前要準備甚麼</strong></summary>

- **一部 Windows 電腦**，用來保存筆記。
- **一個能操作你電腦檔案的 AI 工具**，例如 Claude Code、Codex 或 Google Antigravity，先裝好並登入（[各有甚麼分別](#ai)）。只有網頁聊天的 AI 裝不了。AI 服務的收費另計。
- **想畫新資訊圖才需要 Codex**，用 ChatGPT 帳戶登入（見 [Codex 官方說明](https://learn.chatgpt.com/docs)）。你用別的 AI，也可以交給電腦上的 Codex 畫。沒有它，其他功能照用。

Obsidian、Python、Node 不用先裝，AI 檢查後會問你，你同意才裝。

</details>

<details>
<summary><strong>第 1 步：取得完整安裝包</strong></summary>

打開 [最新正式版本](https://github.com/Adamchanadam/creative-second-brain/releases/latest)，在 **Assets（下載檔案）** 中下載名稱為 `creative-second-brain-版本號.zip` 的檔案。

不要選 `Source code (zip)` 或 `Source code (tar.gz)`；那是程式原始檔，不是完整安裝包。把下載好的 ZIP 交給 AI，或告訴它 ZIP 在你電腦上的位置。

</details>

<details>
<summary><strong>第 2 步：請 AI 處理安裝</strong></summary>

打開 [安裝提示文字](install-prompt.txt)，把全文複製到同一個 AI 對話，並告訴它：

> 請按這份提示和我提供的完整安裝包，幫我安裝創造型第二大腦。我不熟悉技術，請由你完成檢查、安裝和核對；需要我批准或操作的地方，請用日常語言說明。

AI 會先檢查電腦，再一次問齊：你的顯示名稱、筆記庫名稱、放在哪裏、可不可以裝缺少的工具。最後會問要不要在其他專案也能查這個知識庫；用 Claude Code 的話請答要，它的 `/brain-` 指令靠這一步加入。

</details>

<details>
<summary><strong>第 3 步：完成 Obsidian 必要設定</strong></summary>

下面三步是唯一要你在 Obsidian 畫面完成的設定，其餘交給 AI。AI 建好筆記庫後會提示你：

1. AI 交給你**本次筆記資料夾的位置**後，在 Obsidian 選 **Open folder as vault（開啟資料夾作為知識庫）**，選那個資料夾本身；不要另建同名的子資料夾。
2. 在已開啟的知識庫進入「設定 → 關於 → 進階」，找到並開啟「**命令列介面**」。這是讓 AI 能核對及讀取你筆記的功能，不是要你自己打命令。
3. 照畫面提示完成命令列註冊，保持 Obsidian 開啟，然後告訴 AI：「必要設定已完成，請核對」。

<img src="assets/setup/obsidian-cli-1.13.7-zh-tw.png" width="560" alt="Obsidian 設定示例：綠框標出「關於」及「命令列介面」的位置。">

*設定示例：Windows 繁體中文介面。版本或語言不同時，位置可能不一樣；把畫面交給 AI 判斷，不要自行改其他設定。*

裝好後，AI 會給你首頁和筆記的位置，並說明哪些功能能用、哪些還不能。

</details>

<a id="use"></a>
## 日常使用

### 這五件事在首頁按一下就可以

| 想做甚麼 | 在首頁怎樣做 | 通常要多久 |
|---|---|---|
| 存一篇文章或有字幕的 YouTube 影片 | 「存入」，貼上網址，按「存入知識庫」 | 2 至 5 分鐘 |
| 存一段文字 | 「存入」選「貼上全文」 | 2 至 5 分鐘 |
| 存一張圖片 | 「存入」選「一張圖片」，貼上、拖入或選檔案 | 約 4 分鐘 |
| 問一句，找回存過的內容 | 「找回」，按「直接回答」，可以接着追問 | 約 1 分鐘 |
| 把一條問題想清楚 | 「想清楚」，按「深入想」，完成後存成思考紀錄 | 4 至 8 分鐘 |

第一次按下時，首頁會問你用 Claude Code 還是 Codex。它用你已登入的帳戶和訂閱額度，不用 API key。AI 有不清楚的地方會在首頁問你，答完它會接着做；中途可以取消。關掉頁面它也會繼續，只要不關電腦。

首頁直接叫 AI 暫時只支援 Windows。直接開啟離線檔案，或找不到可用的 AI 時，首頁改為提供複製指令，貼到 AI 對話便可。影片裏提到的作品名稱不會上網核對，會標示「未核對」。

### 其他操作在 AI 對話做

先讓 AI 打開你的第二大腦資料夾，再把指令貼到對話。Codex 用 `$brain-`，Claude Code 和 Antigravity 用 `/brain-`。記不住就到首頁「全部操作」按一下複製。

| 想做甚麼 | 貼到 AI 對話的例子 |
|---|---|
| 把材料變成作品 | `$brain-create 請用庫內的學習方法材料，整理一份給同學看的報告。` |
| 為存好的文章畫資訊圖 | `$brain-infographic`：在首頁選好文章，再複製指令 |
| 長期研究一個主題 | `$brain-research` |
| 評估新材料值不值得存 | `$brain-grow` |
| 修復指定問題 | `$brain-fix`，後面補上材料名稱或問題描述 |
| 整理目錄、接續工作、核對 | `$brain-tidy`、`$brain-resume`、`$brain-check` |
| 打開首頁、打開知識星雲 | `$brain-guide`、`$brain-nebula` |

首頁那五件事也可以在 AI 對話做：`$brain-url`、`$brain-text`、`$brain-image`、`$brain-ask`、`$brain-think`。

AI 答問題時可以追問：「哪些有資料支持？哪些是你推論的？」

### 星之搖籃

在知識星雲把幾顆星放進搖籃，AI 讀過那幾篇筆記，寫成新的思考紀錄，存好後變成一顆新星。不知道選哪幾顆，按「✦ 偶遇」，它替你抽三顆。

想讓 AI 在背景寫，到第 ③ 步按「前往 AI 設置」，選 Claude Code 或 Codex 並批准。它用你已登入的帳戶，不用 API key，可以隨時停。沒有設定，就複製指令貼給 AI。Codex 的背景功能只在 Windows 測試過。

<a id="keep"></a>
## 更新與備份

### 更新

輸入 `$brain-update`。先關閉 Obsidian，更新期間不要存入新內容，可能要幾分鐘。筆記和設定會保留；新版核對不過，會自動退回舊版。

1.9.15 沒有這個指令。下載 [最新 ZIP](https://github.com/Adamchanadam/creative-second-brain/releases/latest)，連同 [安裝提示文字](install-prompt.txt) 交給 AI，說明要升級並保留所有筆記。

### 備份

備份整個第二大腦資料夾和技能包（AI 操作這套工具用的檔案），只存首頁連結沒有用。換電腦時，把備份交給新電腦上的 AI。

<a id="notes"></a>
## 使用前要知道

- 筆記在你電腦，但 AI 分析時會讀到內容；在首頁存入新材料時，AI 會讀到庫內筆記的副本，用來找出新舊之間的關連。敏感材料先確認能不能交給那個 AI 服務。
- AI 會看錯。重要用途請回看原文。
- 只在 Windows 驗收過，Mac、Linux 和第二部電腦未完整測試。1.11.0 未用 Codex 實際更新過。
- 出了問題，把畫面或錯誤訊息交給 AI。

## 作者

這是我的作品。我是 Adam Chan，AI 生活策展人。

覺得有用的話，歡迎到 [Ko-fi](https://ko-fi.com/adamchanadam) 請我喝杯咖啡，留言告訴我你用它做了甚麼。贊助會用來付 AI 使用費，繼續改進這些免費工具。

<p align="center"><sub>創造型第二大腦 | Adam Chan</sub></p>
