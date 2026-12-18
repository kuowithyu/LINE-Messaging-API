import os
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)

# 從環境變數讀取 LINE 金鑰與排程驗證密碼
CHANNEL_ACCESS_TOKEN = os.environ.get("LINE_CHANNEL_ACCESS_TOKEN")
CRON_SECRET = os.environ.get("CRON_SECRET", "my_secret_key")

# 在這裡設定你要提醒的群組 ID 與對應的訊息內容
# 取得 Group ID 後，填入下方字典即可
REMINDER_TASKS = {
    "evening_rollcall": {
        "group_id": "C96361c5aa615fff1100c1ae3941332ac",
        "message": "📢 提醒各位：晚點名時間快到了，請準備好！"
    },
    "weekly_report": {
        "group_id": "C96361c5aa615fff1100c1ae3941332ac",
        "message": "📝 每週提醒：記得在今天下班前完成相關資料回報。"
    }
}

def reply_message(reply_token, text):
    """回覆訊息（用來回報 Group ID）"""
    url = "https://api.line.me/v2/bot/message/reply"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {CHANNEL_ACCESS_TOKEN}"
    }
    payload = {
        "replyToken": reply_token,
        "messages": [{"type": "text", "text": text}]
    }
    requests.post(url, headers=headers, json=payload)

def push_message(to_id, text):
    """主動推播訊息到指定群組"""
    url = "https://api.line.me/v2/bot/message/push"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {CHANNEL_ACCESS_TOKEN}"
    }
    payload = {
        "to": to_id,
        "messages": [{"type": "text", "text": text}]
    }
    res = requests.post(url, headers=headers, json=payload)
    return res.status_code, res.text

@app.route("/", methods=["GET"])
def home():
    return "LINE Reminder Bot is running!"

@app.route("/webhook", methods=["POST"])
def webhook():
    body = request.get_json()
    for event in body.get("events", []):
        event_type = event.get("type")
        reply_token = event.get("replyToken")

        # 👇 新增這段：當有新成員加入群組時，自動發送提醒
        if event_type == "memberJoined" and reply_token:
            welcome_text = (
                "👋 歡迎加入群組！請留意以下事項：\n"
                "1. 請先將記事本中的規定閱讀完畢。\n"
                "2. 每天晚間請準時留意點名通知。\n"
                "3. 有問題隨時在群組內發問！"
            )
            reply_message(reply_token, welcome_text)

        # 原本處理 !id 的程式碼（把這裡的 if 改成 elif）
        elif event_type == "message" and event["message"].get("type") == "text":
            text = event["message"]["text"].strip()
            source = event.get("source", {})
            
            # 在群組內輸入 !id 即可取得該群組的 Group ID
            if text == "!id":
                group_id = source.get("groupId")
                if group_id:
                    reply_message(reply_token, f"這個群組的 ID 是：\n{group_id}")
                else:
                    reply_message(reply_token, "這裡不是群組喔，請把我拉進群組後再輸入 !id。")
    return "OK", 200

@app.route("/send_reminder", methods=["GET"])
def send_reminder():
    """供 cron-job.org 呼叫的定時提醒接口"""
    # 簡單的安全驗證，避免被外人隨意觸發
    secret = request.args.get("key")
    task_name = request.args.get("task")
    
    if secret != CRON_SECRET:
        return jsonify({"error": "Unauthorized"}), 401
        
    task = REMINDER_TASKS.get(task_name)
    if not task:
        return jsonify({"error": "Task not found"}), 404
        
    status, resp = push_message(task["group_id"], task["message"])
    return jsonify({"status": status, "response": resp}), status

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
