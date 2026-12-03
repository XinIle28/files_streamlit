# 家庭記帳小管家（Family Expense Tracker）

結合 **OpenAI Agents SDK、Streamlit、Python 與 TiDB Cloud** 開發的 AI 家庭記帳系統。

使用者可以透過自然語言記錄家庭支出、查詢消費紀錄、管理預算及產生月報。系統透過多個 AI Agent 分工處理不同需求，並將金額計算、預算比對及統計工作交由 Python 執行，讓 AI 專注於需求理解、任務處理與文字建議。

---

## 專案功能

### 1. AI 自然語言記帳

- 透過自然語言輸入消費紀錄。
- 自動理解消費項目、金額、日期及家庭成員。
- 根據分類規則及個人分類習慣判斷消費類別。
- 支援新增、查詢、刪除及管理消費紀錄。

### 2. 家庭預算管理

- 管理每月各消費分類的預算。
- 支援家庭成員個別預算設定。
- 自動比對實際支出與預算。
- 查詢各分類的預算使用狀況。

### 3. 多 Agent 協作

依照使用者需求，由不同 Agent 負責對應任務：

| Agent | 負責工作 |
|---|---|
| 櫃台 Agent | 理解使用者需求及分派任務 |
| 記帳員 Agent | 處理消費紀錄 |
| 分析師 Agent | 分析家庭支出 |
| 預算管家 Agent | 查詢預算及預算使用狀況 |
| 省錢教練 Agent | 提供節省開支建議 |
| 月報專員 Agent | 撰寫月報及財務建議 |
| Guardrail Agent | 檢查使用者輸入是否符合系統範圍 |

### 4. 家庭月報

- 統計每月總支出。
- 計算各消費分類的支出金額。
- 比對實際支出與預算。
- 分析家庭成員的消費情況。
- 由 AI 產生財務分析及省錢建議。
- 將月報資料儲存為 JSON 檔案。

### 5. 家規與個人分類習慣

- 使用 OpenAI Vector Store 搜尋家庭規則。
- 將家規內容快取至資料庫。
- 記錄個人消費分類習慣。
- 支援更新家規及同步相關預算設定。

---

## 技術架構

| 技術 | 用途 |
|---|---|
| Python 3 | 核心程式邏輯及資料處理 |
| OpenAI Agents SDK | 多 Agent 協作及工具呼叫 |
| OpenAI API | 自然語言理解及文字生成 |
| Streamlit | 網頁使用介面 |
| TiDB Cloud | 雲端關聯式資料庫 |
| PyMySQL | 資料庫連線 |
| Pydantic | 資料模型及格式驗證 |
| SQLiteSession | 對話記憶管理 |
| OpenAI Vector Store | 家庭規則文件搜尋 |

---

## 系統架構

```text
使用者
  │
  ▼
Streamlit / Command Line
  │
  ▼
Chat Handler
  │
  ▼
櫃台 Agent
  │
  ├── 記帳員 Agent
  ├── 分析師 Agent
  ├── 預算管家 Agent
  ├── 省錢教練 Agent
  └── 月報專員 Agent
          │
          ▼
     Python 業務邏輯
          │
          ├── TiDB Cloud
          ├── SQLiteSession
          └── JSON 月報

家庭規則
  │
  ▼
OpenAI Vector Store
  │
  ▼
規則搜尋與快取更新
```

### 設計原則

本專案將 AI 與 Python 的工作分開：

- **AI Agent：** 負責理解使用者需求、任務分派、工具呼叫及文字建議。
- **Python：** 負責金額計算、資料驗證、預算比較及統計分析。
- **TiDB Cloud：** 儲存家庭消費紀錄、預算相關資料及規則快取。

透過明確的職責分工，降低語言模型在數值計算上的錯誤風險。

---

## 專案結構

```text
files_streamlit/
│
├── .devcontainer/
│   └── devcontainer.json
│
├── .env.example        # 環境變數設定範本
├── .gitignore
│
├── agents_ss.py        # AI Agent 定義
├── app.py              # Streamlit 網頁入口
├── budget.py           # 預算設定及相關邏輯
├── chat.py             # 共用訊息處理邏輯
├── config.py           # 環境設定及共用常數
├── database.py         # TiDB 資料庫連線
├── ledger.py           # 消費紀錄及統計
├── main.py             # 命令列入口
├── models.py           # Pydantic 資料模型
├── preferences.py      # 個人分類習慣
├── prompts.py          # Agent 提示詞
├── refresh.py          # 家規及預算更新
├── report.py           # 月報計算及存檔
├── requirements.txt    # Python 套件清單
├── rules.py            # 家規搜尋及快取
├── tidb-ca.pem         # TiDB TLS CA 憑證
├── tool.py             # Agent 使用的工具
└── utils.py            # 共用工具函式
```

---

## 安裝與執行

### 1. 複製專案

```bash
git clone https://github.com/XinIle28/files_streamlit.git
cd files_streamlit
```

### 2. 建立 Python 虛擬環境

```bash
python -m venv .venv
```

Windows CMD：

```cmd
.venv\Scripts\activate
```

### 3. 安裝套件

```bash
python -m pip install -r requirements.txt
```

### 4. 設定環境變數

專案提供 `.env.example` 作為環境變數設定範本。

在專案根目錄複製範本並建立 `.env`：

Windows CMD：

```cmd
copy .env.example .env
```

接著開啟 `.env`，依照自己的環境填入 OpenAI API Key、模型、Vector Store ID 及 TiDB Cloud 連線資訊。

**注意事項：**

- `.env` 包含個人憑證，請勿提交至 GitHub。
- 公開 Repository 僅保留 `.env.example` 範本。
- 請勿將真實 API Key 或資料庫密碼寫入程式碼。

### 5. 啟動網頁版

```bash
streamlit run app.py
```

### 6. 啟動命令列版

```bash
python main.py
```

---

## 使用方式

啟動網頁版後，可以直接在 Streamlit 介面輸入自然語言需求。

命令列版支援以下固定指令：

| 指令 | 功能 |
|---|---|
| `/月報` | 產生本月月報 |
| `/月報 YYYY-MM` | 產生指定月份月報 |
| `更新家規` | 重新搜尋 Vector Store，更新本機快取及預算 |
| `exit` | 結束程式 |

其他記帳、查詢及預算需求可以使用自然語言輸入。

---

## 資料庫與外部服務

### TiDB Cloud

本專案使用 TiDB Cloud 作為雲端資料庫，透過 PyMySQL 建立連線，並使用 TLS CA 憑證進行連線驗證。

使用者需要自行準備 TiDB Cloud 資料庫，並依照 `.env.example` 設定連線資訊。

### OpenAI

本專案使用 OpenAI API 提供語言模型功能，並透過 OpenAI Agents SDK 建立多 Agent 協作流程。

另外使用 OpenAI Vector Store 搜尋家庭規則文件，支援規則更新與快取管理。

---

## 部署

本專案的網頁介面使用 Streamlit，可部署至 Streamlit Cloud。

部署時需要：

1. 將 GitHub Repository 連接至 Streamlit Cloud。
2. 選擇專案的 `app.py` 作為啟動入口。
3. 在 Streamlit Cloud 的 Secrets 設定中填入所需環境變數。
4. 確認 OpenAI API 與 TiDB Cloud 連線設定正確。

部署環境請勿直接上傳或公開 `.env`。

---

## 安全性與資料管理

- API Key 與資料庫憑證透過環境變數管理。
- `.env`、本機資料庫及敏感資料不應提交至公開 Repository。
- 使用 TLS CA 憑證進行 TiDB 連線驗證。
- SQL 查詢使用參數化方式傳遞資料。
- 金額及預算計算由 Python 負責，避免依賴 AI 直接計算。

---

## 專案目的

本專案以家庭日常記帳為應用情境，實作 AI Agent 協作、工具呼叫、資料庫整合及結構化資料處理。

透過實際開發，將 AI 語言模型與 Python 業務邏輯、雲端資料庫及網頁介面整合，探索 AI Agent 在日常生活管理上的應用。