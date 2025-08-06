"""
chatbot.py
LINE Bot 主程式，處理 webhook 並回應用戶訊息。
"""
import os
import googlemaps
from dotenv import load_dotenv
from google import genai
from flask import Flask, request, abort
from linebot.v3.messaging import MessagingApi, Configuration, ApiClient, ReplyMessageRequest, TextMessage
from linebot.v3.webhook import WebhookHandler
from linebot.v3.webhooks import MessageEvent
from linebot.exceptions import InvalidSignatureError

load_dotenv('API_Key.env')
# 設定環境變數
LINE_CHANNEL_ACCESS_TOKEN = os.getenv('LINE_CHANNEL_ACCESS_TOKEN')
LINE_CHANNEL_SECRET = os.getenv('LINE_CHANNEL_SECRET')
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
GOOGLE_MAPS_API_KEY = os.getenv('GOOGLE_MAPS_API_KEY')


app = Flask(__name__)
configuration = Configuration(access_token=LINE_CHANNEL_ACCESS_TOKEN)
handler = WebhookHandler(LINE_CHANNEL_SECRET)
gmaps = googlemaps.Client(key=GOOGLE_MAPS_API_KEY)
client = genai.Client()

def get_restaurants_nearby(location):
    # 用 Google Maps API 查詢附近餐廳
    places = gmaps.places_nearby(location=location, radius=1000, type='restaurant')
    results = places.get('results', [])
    if not results:
        return "找不到附近的餐廳資訊。"
    reply = "附近餐廳：\n"
    for r in results[:5]:
        reply += f"{r['name']} - {r.get('vicinity', '')}\n"
    return reply


@app.route("/callback", methods=['POST'])
def callback():
    signature = request.headers['X-Line-Signature']
    body = request.get_data(as_text=True)
    try:
        handler.handle(body, signature)
    except InvalidSignatureError:
        abort(400)
    return 'OK'

@app.route("/", methods=['GET'])
def jdw():
    return "work"

@handler.add(MessageEvent)
def handle_message(event):
    user_input = event.message.text

    # 判斷是否為地點/地址（簡單判斷，可自行加強）
    if "台北" in user_input or "高雄" in user_input or "地址" in user_input:
        # 先用 geocode 取得經緯度
        geocode = gmaps.geocode(user_input)
        if geocode:
            location = geocode[0]['geometry']['location']
            reply = get_restaurants_nearby((location['lat'], location['lng']))
        else:
            reply = "找不到該地點，請再確認地址。"
    else:
        # 其他訊息丟給 Gemini 回覆
        response = client.models.generate_content(model='gemini-2.0-flash', contents=user_input)
        reply = response.text

    with ApiClient(configuration) as api_client:
        messaging_api = MessagingApi(api_client)
        messaging_api.reply_message(
            ReplyMessageRequest(
                reply_token=event.reply_token,
                messages=[TextMessage(text=reply)]
            )
        )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))
