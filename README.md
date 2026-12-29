<p align="center">
  <img src="runtime/workspace/assets/brand/creative-second-brain-nebula-logo-v4.png" width="132" alt="創造型第二大腦：星環連結知識節點">
</p>

<h1 align="center">創造型第二大腦</h1>
<p align="center"><strong>CREATIVE 2ND BRAIN</strong></p>
<p align="center">你的材料，你的第二大腦。<br>仰望知識的星空，讓想法相遇。</p>
<p align="center">把文章、文字和圖片交給 AI，整理成你自己的知識庫。<br>之後可以問、可以想、可以寫。</p>
<p align="center"><sub>Adam Chan 作品｜AI 生活策展人｜<a href="https://ko-fi.com/adamchanadam">Ko-fi</a></sub></p>

![創造型第二大腦首頁：保存後的材料、入口與目前狀態](runtime/workspace/assets/brand/creative-second-brain-ui-1.png)

*打開首頁，會看到哪些文章還沒想過、哪些主題有不同意見。按一下複製指令，貼給 AI 就行。圖片可以直接貼上首頁，每一頁都能搜尋全部內容。*

你有沒有存下很多文章，真正要用時，卻想不起哪一篇說過甚麼？

交給它，AI 會存好原文、整理重點，再連到你以前存過的東西。下次問一句，它從你自己的材料找答案，附上出處。

**你只管給材料、提問題。安裝和整理由 AI 動手，做不做由你決定。**

[認識功能](#features) · [開始安裝](#install) · [日常使用](#use) · [更新與備份](#keep)

<a id="features"></a>
## 可以做甚麼

它要配合能操作你電腦檔案的 AI 工具，例如 Codex 或 Claude Code。筆記用 Obsidian（筆記軟體）閱讀，全部放在你電腦的一個資料夾。

- **存入**：網址、論文、YouTube 字幕、文字、圖片。原文和 AI 的解讀分開放。
- **找回**：問一句，AI 從知識庫找答案並附出處，不改動筆記。
- **想清楚**：比較說法、深入分析，過程存成紀錄。也可以長期研究一個主題，你叫它才會做。
- **做成品**：寫報告、比較或文章，也可以畫資訊圖。成品不會自動存回知識庫。
- **維護**：接續中斷的工作、修復內容、整理目錄、更新版本。

![知識成果：把已保存材料整理成可閱讀的成果頁](runtime/workspace/assets/brand/creative-second-brain-ui-2.png)

*文章頁：重點、來源和資訊圖放在一起，也能跳到它在星雲的位置。*

![知識星雲：以關係探索已保存的知識](runtime/workspace/assets/brand/creative-second-brain-ui-3.png)

*知識星雲：星是文章和概念，線是它們的關係。*

截圖內容是示例，剛裝好時知識庫是空的。

例如，你正在準備一份「怎樣學得更有效」的報告：先保存幾篇學習方法的文章，再請 AI 比較它們的共同點與分歧，最後用這些材料整理報告。日後讀到新文章，也能回頭看看它補充或挑戰了甚麼。

<a id="install"></a>
## 安裝

### 開始前：你要先準備的東西

- **一部 Windows 電腦**，用來保存筆記。
- **一個能操作你電腦檔案的 AI 工具**，例如 Codex 或 Claude Code，先裝好並登入。只有網頁聊天的 AI 裝不了。Google Antigravity、騰訊 WorkBuddy 等可以試，但未驗收。AI 服務的收費另計。
- **想畫新資訊圖才需要 Codex**，用 ChatGPT 帳戶登入（見 [Codex 官方說明](https://learn.chatgpt.com/docs)）。你用別的 AI，也可以交給電腦上的 Codex 畫。沒有它，其他功能照用。

Obsidian、Python、Node 不用先裝，AI 檢查後會問你，你同意才裝。

### 1. 取得完整安裝包

打開 [最新正式版本](https://github.com/Adamchanadam/creative-second-brain/releases/latest)，在 **Assets（下載檔案）** 中下載名稱為 `creative-second-brain-版本號.zip` 的檔案。

不要選 `Source code (zip)` 或 `Source code (tar.gz)`；那是程式原始檔，不是完整安裝包。把下載好的 ZIP 交給 AI，或告訴它 ZIP 在你電腦上的位置。

### 2. 請 AI 處理安裝

打開 [安裝提示文字](install-prompt.txt)，把全文複製到同一個 AI 對話，並告訴它：

> 請按這份提示和我提供的完整安裝包，幫我安裝創造型第二大腦。我不熟悉技術，請由你完成檢查、安裝和核對；需要我批准或操作的地方，請用日常語言說明。

AI 會先檢查電腦，再一次問齊：你的顯示名稱、筆記庫名稱、放在哪裏、可不可以裝缺少的工具。最後會問要不要在其他專案也能查這個知識庫；用 Claude Code 的話請答要，它的 `/brain-` 指令靠這一步加入。

**已經有 Obsidian 筆記？先告訴 AI。** 目前接不進來，要另開一個新的知識庫，原來的筆記不會被搬動或覆寫。用本工具 1.9.15 或之後版本建立的，可以升級。

### 3. 完成 Obsidian 必要設定，拿到自己的首頁

下面三步是唯一要你在 Obsidian 畫面完成的設定，其餘交給 AI。AI 建好筆記庫後會提示你：

1. AI 交給你**本次筆記資料夾的位置**後，在 Obsidian 選 **Open folder as vault（開啟資料夾作為知識庫）**，選那個資料夾本身；不要另建同名的子資料夾。
2. 在已開啟的知識庫進入「設定 → 關於 → 進階」，找到並開啟「**命令列介面**」。這是讓 AI 能核對及讀取你筆記的功能，不是要你自己打命令。
3. 照畫面提示完成命令列註冊，保持 Obsidian 開啟，然後告訴 AI：「必要設定已完成，請核對」。

<img src="assets/setup/obsidian-cli-1.13.7-zh-tw.png" width="560" alt="Obsidian 設定示例：綠框標出「關於」及「命令列介面」的位置。">

*設定示例：Windows 繁體中文介面。版本或語言不同時，位置可能不一樣；把畫面交給 AI 判斷，不要自行改其他設定。*

裝好後，AI 會給你首頁和筆記的位置，並說明哪些功能能用、哪些還不能。

<a id="use"></a>
## 日常使用

先讓 AI 打開你的第二大腦資料夾，再把指令貼到對話。Codex 用 `$brain-`，Claude Code 用 `/brain-`。記不住就到首頁按一下複製。

| 想做甚麼 | 貼到 AI 對話的例子 |
|---|---|
| 開啟自己的首頁 | `$brain-guide` |
| 保存一篇文章 | `$brain-url`，後面貼上文章網址 |
| 保存一段文字 | `$brain-text`，下一行貼上完整原文 |
| 保存一張圖片 | `$brain-image`，並附上原圖 |
| 問一句，找回存過的內容 | `$brain-ask 我存過哪些關於學習方法的文章？` |
| 為已入庫知識製作資訊圖 | `$brain-infographic`：在首頁選好文章，再複製指令 |
| 修復指定問題 | `$brain-fix`，後面補上材料名稱或問題描述 |
| 用已存材料思考 | `$brain-think 請比較庫內不同學習方法的共同點與分歧，列出依據。` |
| 把材料變成作品 | `$brain-create 請用庫內的學習方法材料，整理一份給同學看的報告。` |
| 看知識之間的關係 | `$brain-nebula` |

存好後打開文章頁看看。AI 答問題時可以追問：「哪些有資料支持？哪些是你推論的？」

其他指令在首頁「全部操作」：評估新材料 `$brain-grow`、研究主題 `$brain-research`、整理目錄 `$brain-tidy`、接續工作 `$brain-resume`、核對 `$brain-check`。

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

## 使用前要知道

- 筆記在你電腦，但 AI 分析時會讀到內容。敏感材料先確認能不能交給那個 AI 服務。
- AI 會看錯。重要用途請回看原文。
- 只在 Windows 驗收過，Mac、Linux 和第二部電腦未完整測試。1.10.0 未用 Codex 實際更新過。
- 出了問題，把畫面或錯誤訊息交給 AI。

## 作者

這是我的作品。我是 Adam Chan，AI 生活策展人。

覺得有用的話，歡迎到 [Ko-fi](https://ko-fi.com/adamchanadam) 請我喝杯咖啡，留言告訴我你用它做了甚麼。贊助會用來付 AI 使用費，繼續改進這些免費工具。

<p align="center"><sub>創造型第二大腦 | Adam Chan</sub></p>
