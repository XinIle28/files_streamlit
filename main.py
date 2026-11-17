"""家庭記帳小管家：命令列入口。

資料流：
    使用者 → 櫃台(reception) → 記帳員 / 分析師 / 預算管家 / 省錢教練 / 月報專員
    金額一律由 Python 計算，AI 只負責理解需求與產生文字。

執行方式：python main.py
（網頁版：streamlit run app.py，兩者共用 chat.py 的處理邏輯）
"""

from __future__ import annotations

from pathlib import Path

from agents import SQLiteSession

from chat import handle_message, init_storage
from config import CONVERSATION_DB, MODEL


def main() -> None:
    if not MODEL:
        raise SystemExit("尚未設定環境變數 MODEL，請檢查 .env。")

    # 每次程式啟動時，自動清除舊的對話記憶資料庫與 WAL 暫存檔
    for suffix in ("", "-wal", "-shm"):
        db_file = Path(f"{CONVERSATION_DB}{suffix}")
        if db_file.exists():
            db_file.unlink()

    init_storage()

    session = SQLiteSession("family_expense_session", str(CONVERSATION_DB))

    print("\n記帳系統已啟動！")
    print("櫃台人員為您服務")
    print("輸入 /月報 產生本月月報（或 /月報 YYYY-MM 指定月份）。")
    print("輸入 更新家規 可重新從 Vector Store 搜尋，並更新本機快取與預算檔。")
    print("輸入 exit 即可結束對話。")

    while True:
        try:
            user_input = input("\n你：").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n櫃台人員：下次見！")
            break

        if user_input.lower() == "exit":
            print("櫃台人員：下次見！")
            break
        if not user_input:
            continue

        reply = handle_message(user_input, session)
        if reply.usage:
            print(reply.usage)
        print(reply.text)


if __name__ == "__main__":
    main()
