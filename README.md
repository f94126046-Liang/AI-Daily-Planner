# DailyPlanner｜AI 每日行動規劃助手

DailyPlanner 是一個 Streamlit 網頁專題：使用者輸入目標與截止日，Groq 生成式 AI 拆解任務，Python 再依每日可用時間安排計畫，並支援完成勾選、手動調整和 JSON 匯出。

## 功能

- 繁體中文介面與 Streamlit 版面
- Groq API 產生結構化的任務、估時、重要度與前置關係
- 沒有 API 金鑰時，以內建展示模式產生範例任務
- Python 排程器遵守每日分鐘上限，並提示截止日前排不完的工作
- 編輯任務、完成追蹤、手動新增任務、匯出 JSON 備份

## 本機執行

需要 Python 3.10 或更新版本。

```bash
python -m venv .venv
```

Windows PowerShell 啟用虛擬環境：

```powershell
.venv\Scripts\Activate.ps1
```

安裝套件並啟動：

```bash
pip install -r requirements.txt
streamlit run app.py
```

不設金鑰也可以用展示模式。啟用 AI 時，在專案建立 `.streamlit/secrets.toml`：

```toml
GROQ_API_KEY = "貼上你自己的 Groq API key"
```

該檔已加入 `.gitignore`，不要將 API key 推送到 GitHub。

## 發布到網路

本程式使用 Python 與 Groq API，因此以 GitHub 儲存程式碼，再由 Streamlit Community Cloud 執行網站。GitHub Pages 是靜態網站服務，不能直接執行 Streamlit Python app，也不應把 API key 放在瀏覽器端。

1. 在 GitHub 建立 repository，例如 `daily-planner`。
2. 將 `app.py`、`requirements.txt`、`README.md` 和 `.gitignore` 上傳到 repository 根目錄，並一併上傳 `.streamlit/config.toml`（保留 `.streamlit` 資料夾路徑）。不要上傳 `.streamlit/secrets.toml`，因為它含有 API key。
3. 登入 [Streamlit Community Cloud](https://share.streamlit.io/)，選 **Create app**，連結 GitHub repository，主程式選 `app.py`。
4. 在部署設定的 **Secrets** 貼上以下內容，將引號中的字換成自己的 key：

   ```toml
   GROQ_API_KEY = "你的 Groq API key"
   ```

5. 按部署。完成後會取得可分享的 `*.streamlit.app` 網址。後續推送 GitHub 更新，Streamlit Cloud 會更新 app。

## 技術分工

- **生成式 AI**：將自然語言目標轉為有前置關係的任務建議。
- **Python**：欄位檢查、日期處理、相依排序、每日時間分配與未排入工作計算。
- **Streamlit**：輸入表單、任務清單、進度互動和匯出介面。
- **JSON**：下載及備份任務資料。MVP 的 session state 會在服務工作階段重設時清空，重要計畫請下載備份。

## 專題限制

- AI 對任務估時可能不準，使用者可以手動修改。
- 目前固定行程以不能工作的日期或文字備註輸入，尚未串接 Google Calendar。
- 目前一次規劃一個主目標，子任務共用主目標截止日。
- Streamlit Cloud secrets 保護 API key；任何公開服務仍需注意 API 使用額度，不要將 key 放在 GitHub repository。
