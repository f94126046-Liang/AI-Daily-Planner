# DailyPlanner｜AI 每日行動規劃助手

DailyPlanner 是一個 Streamlit 網頁專題：使用者輸入目標與截止日，Groq 生成式 AI (模型：openai/gpt-oss-20b)拆解任務，Python 再依每日可用時間安排計畫，並支援完成勾選、手動調整和 JSON 匯出。

## 功能

- 繁體中文介面與 Streamlit 版面
- Groq API 產生結構化的任務、估時、重要度與前置關係
- 沒有 API 金鑰時，以內建展示模式產生範例任務
- Python 排程器遵守每日分鐘上限，並提示截止日前排不完的工作
- 編輯任務、完成追蹤、手動新增任務、匯出 JSON 備份
- 月曆月檢視與週／日檢視，任務顯示確切時段並可拖曳改期
- 每天最多自動安排一項拆分任務；較長任務可跨日續排
- 每週固定行程與已確定單次行程會顯示在月曆並排除於任務時段
- 使用瀏覽器 localStorage 在同一裝置自動保留任務、行程、排程設定和拖曳結果
- 可匯入先前下載的 JSON 備份繼續進度
- 可連續加入多個目標；新增任務會保留舊任務時段並避開已固定的安排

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

## 技術分工

- **生成式 AI**：將自然語言目標轉為有前置關係的任務建議。
- **Python**：欄位檢查、日期處理、相依排序、每日時間分配與未排入工作計算。
- **Streamlit**：輸入表單、任務清單、進度互動和匯出介面。
- **streamlit-calendar / FullCalendar**：月曆顯示與任務拖曳；拖曳後會檢查工作時段、截止日和時段重疊。
- **streamlit-extras Local Storage Manager**：在同一裝置的瀏覽器 localStorage 保存任務資料，重開網頁後讀回。
- **JSON**：下載及備份任務、行程、排程設定與月曆拖曳結果，也可匯入舊檔繼續。

## 注意事項

- AI 對任務估時可能不準，使用者可以手動修改。
- 目前支援每週固定行程和單次行程，未串接 Google Calendar。
- 多個目標可共用每日可安排時段；舊任務時段會保留，新任務依各自截止日排入其餘空檔。
- localStorage 只跟著目前瀏覽器；清除瀏覽器網站資料、換瀏覽器或換裝置後不會自動同步，建議定期下載 JSON 備份。
