"""家庭記帳小管家：Streamlit 網頁介面。

執行方式：streamlit run app.py
處理邏輯在 chat.py（和命令列版 main.py 共用），這裡只負責畫面。
"""

from __future__ import annotations

import asyncio
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import streamlit as st
import os

# 讀取 Streamlit Cloud Secrets
try:
    secrets = st.secrets
    st.write("MODEL 是否載入：", bool(os.getenv("MODEL")))
st.write("MODEL 名稱：", os.getenv("MODEL", "未讀取"))
except Exception:
    secrets = {}

for key in (
    "OPENAI_API_KEY",
    "MODEL",
    "SHOW_USAGE",
    "VECTOR_STORE_ID",
):
    if key in secrets:
        os.environ[key] = str(secrets[key])
if not os.getenv("MODEL"):
    st.error("Secrets 中沒有讀取到 MODEL，請檢查設定。")
    st.stop()

from agents import SQLiteSession

from chat import handle_message, init_storage
from config import DATA_DIR, MODEL

# 網頁版用自己的對話資料庫，不會和命令列版（啟動時會清掉 conversations.db）互相影響
WEB_CONVERSATION_DB = DATA_DIR / "web_conversations.db"

st.set_page_config(page_title="家庭記帳小管家", page_icon="🧾")


def _init_worker_loop() -> None:
    # Agents SDK 的 Runner.run_sync 需要所在的執行緒有 event loop；
    # 工作執行緒預設沒有，先建立一個，之後每次呼叫都沿用同一個 loop。
    asyncio.set_event_loop(asyncio.new_event_loop())


@st.cache_resource
def get_worker() -> ThreadPoolExecutor:
    """整個伺服器只執行一次：清掉舊對話、初始化資料庫、建立專用工作執行緒。

    只開 1 個執行緒，讓所有 AI 呼叫都在同一個 event loop 上依序處理
    （OpenAI 連線可重複使用；代價是多人同時送出時要排隊）。
    """
    for suffix in ("", "-wal", "-shm"):
        db_file = Path(f"{WEB_CONVERSATION_DB}{suffix}")
        if db_file.exists():
            db_file.unlink()
    init_storage()
    return ThreadPoolExecutor(max_workers=1, initializer=_init_worker_loop)


def new_session() -> SQLiteSession:
    """每個瀏覽器分頁一個獨立的對話記憶（id 不重複，不會互相看到對方的對話）。"""
    return SQLiteSession(f"web_{uuid.uuid4().hex[:8]}", str(WEB_CONVERSATION_DB))


def show(role: str, text: str, preformatted: bool = False, usage: str = "") -> None:
    with st.chat_message(role):
        if role == "user":
            st.text(text)
        elif preformatted:
            st.code(text, language="text")  # 月報要靠空白對齊，用等寬字型
        else:
            # 單一換行也要換行；$ 跳脫，避免被當成數學公式
            st.markdown(text.replace("$", "\\$").replace("\n", "  \n"))
        if usage:
            st.caption(usage)


# ---------- 啟動檢查 ----------
if not MODEL:
    st.error("尚未設定環境變數 MODEL，請檢查 .env。")
    st.stop()

worker = get_worker()

if "messages" not in st.session_state:
    st.session_state.messages = []
    st.session_state.session = new_session()

# ---------- 側邊欄 ----------
queued = None
with st.sidebar:
    st.header("🧾 家庭記帳小管家")
    st.caption("直接輸入就能記帳或詢問，例如「午餐 120」、「這個月誰花最多？」")
    if st.button("📊 本月月報"):
        queued = "/月報"
    if st.button("🔄 更新家規"):
        queued = "更新家規"
    if st.button("🗑️ 清除對話"):
        st.session_state.messages = []
        st.session_state.session = new_session()
        st.rerun()

# ---------- 主畫面 ----------
st.title("家庭記帳小管家")

if not st.session_state.messages:
    st.info("你好！輸入花費即可記帳（例如「午餐 120」），也可以問統計、預算，或按左邊的按鈕產生月報。")

for m in st.session_state.messages:
    show(m["role"], m["text"], m.get("preformatted", False), m.get("usage", ""))

prompt = st.chat_input("輸入記帳或問題…") or queued
if prompt:
    st.session_state.messages.append({"role": "user", "text": prompt})
    show("user", prompt)

    with st.spinner("處理中…"):
        reply = worker.submit(handle_message, prompt, st.session_state.session).result()

    st.session_state.messages.append(
        {"role": "assistant", "text": reply.text,
         "preformatted": reply.preformatted, "usage": reply.usage}
    )
    show("assistant", reply.text, reply.preformatted, reply.usage)
