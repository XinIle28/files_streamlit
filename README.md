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

本專案採用分層式架構，將使用者介面、對話處理、AI Agent、Python 業務邏輯及資料儲存分開設計。

使用者可以透過 Streamlit 網頁介面或命令列輸入需求，系統統一交由 `chat.py` 處理，再由櫃台 Agent 判斷使用者意圖，將任務交給適合的 Agent。各 Agent 透過工具呼叫 Python 函式，完成資料操作、預算計算及統計分析。

### 1. 整體系統架構

```mermaid
flowchart TB
    U["使用者"]
    UI["使用者介面"]

    U --> UI
    UI --> WEB["Streamlit<br/>app.py"]
    UI --> CLI["Command Line<br/>main.py"]

    WEB --> CHAT["對話處理中心<br/>chat.py"]
    CLI --> CHAT

    CHAT --> GUARD["Guardrail<br/>輸入檢查"]
    GUARD --> RECEPTION["櫃台 Agent<br/>需求理解與任務分派"]

    RECEPTION --> A1["記帳員 Agent"]
    RECEPTION --> A2["分析師 Agent"]
    RECEPTION --> A3["預算管家 Agent"]
    RECEPTION --> A4["省錢教練 Agent"]
    RECEPTION --> A5["月報專員 Agent"]

    A1 --> TOOLS["Tool Functions<br/>tool.py"]
    A2 --> TOOLS
    A3 --> TOOLS
    A4 --> TOOLS
    A5 --> TOOLS

    TOOLS --> LOGIC["Python 業務邏輯"]

    LOGIC --> LEDGER["消費紀錄<br/>ledger.py"]
    LOGIC --> BUDGET["預算管理<br/>budget.py"]
    LOGIC --> PREF["個人分類習慣<br/>preferences.py"]
    LOGIC --> REPORT["月報處理<br/>report.py"]

    LEDGER --> DB["TiDB Cloud"]
    BUDGET --> DB
    PREF --> DB
    REPORT --> FILE["JSON 月報"]

    RULES["家庭規則<br/>OpenAI Vector Store"] --> REFRESH["規則更新與快取<br/>refresh.py / rules.py"]
    REFRESH --> DB

    CHAT --> SESSION["對話記憶<br/>SQLiteSession"]
```

### 2. 使用者介面層（User Interface Layer）

系統提供兩種使用方式，兩者共用相同的對話處理邏輯。

| 模組 | 檔案 | 負責工作 |
|---|---|---|
| Streamlit 網頁介面 | `app.py` | 提供網頁操作介面，接收使用者輸入並顯示回覆 |
| 命令列介面 | `main.py` | 提供終端機操作方式，接收使用者輸入 |
| 對話處理中心 | `chat.py` | 統一處理使用者訊息、Agent 執行流程及回覆內容 |

將介面與核心邏輯分離，可以讓網頁版與命令列版共用同一套業務流程，避免重複實作。

### 3. AI Agent 協作層（Agent Layer）

本專案使用 OpenAI Agents SDK 建立多 Agent 協作流程，由櫃台 Agent 作為主要入口，負責理解需求及分派任務。

| Agent | 主要職責 | 工作內容 |
|---|---|---|
| 櫃台 Agent | 需求理解與任務分派 | 分析使用者輸入，判斷需求並交由對應 Agent 處理 |
| 記帳員 Agent | 消費紀錄管理 | 處理新增、查詢、刪除及消費紀錄相關需求 |
| 分析師 Agent | 消費數據分析 | 分析家庭支出、分類統計及消費狀況 |
| 預算管家 Agent | 預算管理 | 查詢預算設定、支出金額及預算使用狀況 |
| 省錢教練 Agent | 財務建議 | 根據消費及預算資訊提供節省開支的建議 |
| 月報專員 Agent | 月報生成 | 整合月報統計結果，撰寫每月財務分析與建議 |
| Guardrail Agent | 輸入安全檢查 | 檢查使用者輸入是否符合系統設定的使用範圍 |

各 Agent 依照自己的職責處理任務，並透過工具呼叫與 Python 業務邏輯互動。

### 4. 工具與業務邏輯層（Tools & Business Logic Layer）

AI Agent 不直接負責資料庫操作及複雜數值計算，而是透過 `tool.py` 中定義的工具呼叫 Python 函式，再由對應模組完成實際工作。

| 模組 | 負責工作 |
|---|---|
| `tool.py` | 定義提供給 Agent 使用的工具，負責串接 Agent 與 Python 函式 |
| `ledger.py` | 處理消費紀錄新增、刪除、查詢及統計 |
| `budget.py` | 管理預算設定及預算相關邏輯 |
| `preferences.py` | 管理個人消費分類習慣 |
| `report.py` | 負責月報統計資料處理及 JSON 檔案輸出 |
| `rules.py` | 搜尋家庭規則及管理規則快取 |
| `refresh.py` | 更新家庭規則及同步相關設定 |
| `utils.py` | 提供日期處理、資料庫連線管理等共用函式 |
| `models.py` | 定義資料結構及 Pydantic 驗證模型 |
| `config.py` | 集中管理環境變數、模型設定及共用常數 |

**核心設計原則：AI 負責理解，Python 負責計算。**

例如，使用者輸入「這個月餐飲花了多少錢？」時，AI 負責理解查詢意圖並呼叫對應工具，接著由 Python 從資料庫取得消費紀錄並計算總額，最後再由 AI 將結果整理成容易閱讀的文字。

這種設計可以降低語言模型直接進行數值運算所產生的錯誤。

### 5. 資料儲存層（Data Storage Layer）

本專案依照資料用途使用不同的儲存方式。

| 儲存技術 | 用途 | 儲存內容 |
|---|---|---|
| TiDB Cloud | 雲端關聯式資料庫 | 家庭消費紀錄、預算相關資料及個人分類習慣等 |
| SQLiteSession | 對話記憶 | Agent 對話歷程 |
| OpenAI Vector Store | 文件搜尋 | 家庭規則及相關文件 |
| JSON | 月報檔案 | 每月統計結果及月報資料 |

#### TiDB Cloud

使用 `database.py` 建立資料庫連線，透過 PyMySQL 與 TiDB Cloud 溝通。

其他業務模組透過資料庫連線執行資料新增、查詢、更新及刪除等操作。

#### SQLiteSession

用於保存 Agent 對話歷程，讓系統能夠在對話過程中保留相關上下文。

#### OpenAI Vector Store

用於搜尋家庭規則文件。當使用者需要查詢或更新家規時，系統可以透過 Vector Store 搜尋相關內容，再將需要的規則同步至本機快取。

#### JSON 月報

月報資料經過 Python 統計處理後，可以輸出為 JSON 格式，保存每月的統計結果。

### 6. 主要執行流程

以下以使用者輸入一筆消費紀錄為例，說明系統如何完成一次記帳操作。

```mermaid
sequenceDiagram
    actor User as 使用者
    participant UI as Streamlit / CLI
    participant Chat as chat.py
    participant Agent as 櫃台 Agent
    participant Clerk as 記帳員 Agent
    participant Tool as tool.py
    participant Python as ledger.py
    participant DB as TiDB Cloud

    User->>UI: 輸入消費紀錄
    UI->>Chat: 傳送使用者訊息
    Chat->>Agent: 啟動 Agent 流程
    Agent->>Clerk: 分派記帳任務
    Clerk->>Tool: 呼叫記帳工具
    Tool->>Python: 執行新增消費紀錄
    Python->>DB: 寫入消費資料
    DB-->>Python: 回傳執行結果
    Python-->>Tool: 回傳處理結果
    Tool-->>Clerk: 回傳工具結果
    Clerk-->>Agent: 回報任務結果
    Agent-->>Chat: 產生回覆
    Chat-->>UI: 傳回處理結果
    UI-->>User: 顯示記帳結果
```

整體流程可分為以下步驟：

1. **接收需求：** 使用者透過 Streamlit 或命令列輸入自然語言。
2. **訊息處理：** `chat.py` 接收訊息並啟動 Agent 流程。
3. **需求判斷：** 櫃台 Agent 理解使用者意圖，判斷需要執行的任務。
4. **任務分派：** 將任務交給對應的 Agent。
5. **工具呼叫：** Agent 透過 `tool.py` 呼叫對應的 Python 函式。
6. **資料處理：** Python 執行資料驗證、資料庫操作或數值計算。
7. **結果回傳：** 工具將執行結果回傳給 Agent。
8. **產生回覆：** Agent 整理處理結果，再透過 `chat.py` 回傳使用者介面。

### 7. 月報產生流程

月報採用「Python 負責統計，AI 負責分析建議」的方式處理。

1. 使用者輸入 `/月報` 或指定月份。
2. `chat.py` 判斷為月報指令。
3. Python 從資料庫取得指定月份的消費紀錄及預算資料。
4. 由 Python 計算總支出、分類統計及預算使用情況。
5. 將統計結果交給月報 Agent。
6. 月報 Agent 根據統計資料撰寫分析與省錢建議。
7. 將月報資料輸出為 JSON 檔案，並將結果回傳使用者。

透過這種方式，統計數字由 Python 計算，AI 不需要自行推算金額，可以專注於解讀數據及產生建議。

---

## 設計特色

1. **多 Agent 分工：** 依照不同任務拆分 Agent，降低單一 Agent 承擔過多職責的複雜度。
2. **介面與邏輯分離：** Streamlit 與命令列共用同一套訊息處理流程。
3. **AI 與 Python 分工：** AI 處理自然語言及文字生成，Python 負責精確計算及資料操作。
4. **雲端資料庫整合：** 使用 TiDB Cloud 保存家庭記帳資料。
5. **知識檢索：** 使用 OpenAI Vector Store 搜尋家庭規則，讓系統能依照規則處理需求。
6. **模組化設計：** 將 Agent、資料庫、預算、記帳、月報及規則管理拆分成獨立模組，方便維護及擴充。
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
