from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import os
import sys
from datetime import date

# 自作モジュールのインポートを解決するため、カレントディレクトリをパスに追加
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from predictor import StockPredictor
from sentiment import NewsSentimentAnalyzer
from sectors import get_sector_performances, get_sector_stocks_ranking, resolve_ticker_by_name, warmup_all_predictors

app = FastAPI(title="Tokyo Stock Prediction API", version="1.0.0")

# CORSの設定（フロントエンドからの非同期リクエストを許可）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# センチメント分析器の初期化
sentiment_analyzer = NewsSentimentAnalyzer()

# 予測モデルのメモリキャッシュ
# 構造: { ticker: { "predictor": StockPredictorInstance, "date": date.today() } }
predictors_cache = {}

# 起動時にバックグラウンドで全主要銘柄の事前学習（キャッシュ構築）を開始
#warmup_all_predictors(predictors_cache)

@app.get("/api/sectors")
def get_sectors():
    """
    東証セクター別の騰落率を取得するエンドポイント
    """
    try:
        performances = get_sector_performances()
        return {"status": "success", "data": performances}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch sectors: {str(e)}")

@app.get("/api/news")
def get_news(ticker: str = None):
    """
    ニュース一覧と全体の感情スコアを取得するエンドポイント
    """
    try:
        sentiment_data = sentiment_analyzer.get_market_sentiment(ticker)
        return {"status": "success", "data": sentiment_data}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch news: {str(e)}")

@app.get("/api/sector_stocks")
def get_sector_stocks(sector: str = Query(..., description="セクターETFのティッカー (例: 1622.T)")):
    """
    指定セクターの主要構成銘柄の当日の騰落率ランキングを取得するエンドポイント
    """
    try:
        ranking = get_sector_stocks_ranking(sector)
        return {"status": "success", "data": ranking}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch sector stocks: {str(e)}")

@app.get("/api/sector_predict_ranking")
def get_sector_predict_ranking(sector: str = Query(..., description="セクターETFのティッカー (例: 1622.T)")):
    """
    指定セクター内の構成銘柄のうち、今後5日間で最も上昇すると予測される銘柄ベスト3を算出する
    """
    from sectors import SECTOR_STOCKS_MAP
    if sector not in SECTOR_STOCKS_MAP:
        raise HTTPException(status_code=400, detail="無効なセクターコードです。")
        
    stocks = SECTOR_STOCKS_MAP[sector]
    today_date = date.today()
    results = []
    
    for s in stocks:
        ticker = s["ticker"]
        name = s["name"]
        
        try:
            # キャッシュがあればそれを利用、無ければその場で取得
            if ticker in predictors_cache and predictors_cache[ticker]["date"] == today_date:
                predictor = predictors_cache[ticker]["predictor"]
                # センチメントデータはキャッシュ時のものを使用
                sentiment_data = sentiment_analyzer.get_market_sentiment(ticker)
                sentiment_score = sentiment_data.get("score", 0.0)
                pred_res = predictor.predict(sentiment_score=sentiment_score)
            else:
                sentiment_data = sentiment_analyzer.get_market_sentiment(ticker)
                sentiment_score = sentiment_data.get("score", 0.0)
                predictor = StockPredictor(ticker)
                pred_res = predictor.predict(sentiment_score=sentiment_score)
                predictors_cache[ticker] = {
                    "predictor": predictor,
                    "date": today_date
                }
                
            # 5日間の予測値の中で、最大の価格と最大上昇率を計算
            max_pred_pct = -999.0
            best_day_label = ""
            best_price = 0.0
            
            day_labels = {
                "t1": "明日 (T+1)",
                "t2": "明後日 (T+2)",
                "t3": "3日後 (T+3)",
                "t4": "4日後 (T+4)",
                "t5": "5日後 (T+5)"
            }
            
            import math
            for day, day_data in pred_res["predictions"].items():
                change_pct = day_data["change_pct"]
                price = day_data.get("price", 0.0)
                if math.isnan(change_pct) or math.isinf(change_pct):
                    change_pct = 0.0
                if math.isnan(price) or math.isinf(price):
                    price = 0.0
                if change_pct > max_pred_pct:
                    max_pred_pct = change_pct
                    best_price = price
                    best_day_label = day_labels.get(day, day)
                    
            last_close = pred_res.get("last_close", 0.0)
            if math.isnan(last_close) or math.isinf(last_close):
                last_close = 0.0

            results.append({
                "ticker": ticker,
                "name": name,
                "max_change_pct": round(max_pred_pct, 2),
                "best_price": round(best_price, 2),
                "best_day": best_day_label,
                "last_close": round(last_close, 2)
            })
        except Exception as e:
            print(f"Failed to rank {ticker} in sector {sector}: {e}")
            
    # 上昇率の降順でソートし、ベスト3を切り出す
    results.sort(key=lambda x: x["max_change_pct"], reverse=True)
    return {"status": "success", "data": results[:3]}

@app.get("/api/predict")
def get_prediction(ticker: str = Query(..., description="銘柄コードまたは企業名 (例: トヨタ, 7203)")):
    """
    特定銘柄の明日から1週間（5営業日）の予測値を取得するエンドポイント
    """
    # 銘柄名またはコードの解決
    resolved = resolve_ticker_by_name(ticker)
    if not resolved:
        raise HTTPException(status_code=400, detail=f"銘柄名またはコード '{ticker}' が解決できませんでした。")
        
    processed_ticker = resolved["ticker"]
    company_name = resolved["name"]
        
    try:
        # まず対象銘柄のセンチメント（ニュース）を取得
        sentiment_data = sentiment_analyzer.get_market_sentiment(processed_ticker)
        sentiment_score = sentiment_data.get("score", 0.0)
        
        # 予測モデルキャッシュの適用
        today_date = date.today()
        if processed_ticker in predictors_cache and predictors_cache[processed_ticker]["date"] == today_date:
            predictor = predictors_cache[processed_ticker]["predictor"]
        else:
            predictor = StockPredictor(processed_ticker)
            # 初回ロード時にキャッシュに保存（predict実行で学習される）
            predictors_cache[processed_ticker] = {
                "predictor": predictor,
                "date": today_date
            }
            
        prediction_result = predictor.predict(sentiment_score=sentiment_score)
        # 解決された企業名をマージしてフロントへ返す
        prediction_result["company_name"] = company_name
        
        return {
            "status": "success",
            "prediction": prediction_result,
            "sentiment": sentiment_data
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Prediction failed for ticker {processed_ticker}: {str(e)}")

class DiscordPayload(BaseModel):
    webhook_url: str
    ticker: str
    company_name: str
    last_close: float
    predictions: dict
    explanation: dict

@app.post("/api/send_discord")
def send_to_discord(payload: DiscordPayload):
    import requests
    
    fields = []
    
    # 5日間の予測値のリスト
    for day in ["t1", "t2", "t3", "t4", "t5"]:
        p = payload.predictions.get(day)
        if p:
            date_str = p.get("date", "")
            price = p.get("price", 0.0)
            change = p.get("change_pct", 0.0)
            sign = "+" if change >= 0 else ""
            color_emoji = "🟢" if change >= 0 else "🔴"
            
            day_label = {
                "t1": "明日 (T+1)",
                "t2": "明後日 (T+2)",
                "t3": "3日後 (T+3)",
                "t4": "4日後 (T+4)",
                "t5": "5日後 (T+5)"
            }.get(day, day)
            
            fields.append({
                "name": f"{day_label} - {date_str}",
                "value": f"{color_emoji} **¥{price:,.1f}** ({sign}{change}%)",
                "inline": True
            })
            
    reasons_text = ""
    for r in payload.explanation.get("reasons", []):
        reasons_text += f"• {r}\n"
        
    features_text = ""
    for f in payload.explanation.get("top_features", []):
        features_text += f"• {f['name']}: **{f['importance']}%**\n"

    embed = {
        "title": f"📈 AI株価予測レポート: {payload.company_name} [{payload.ticker.split('.')[0]}]",
        "description": f"現在値 (終値): **¥{payload.last_close:,.1f}**\n\n**【AIの予測モデルによる1週間先までの終値予想】**",
        "color": 3447003,  # Discordブルー
        "fields": fields,
        "footer": {
            "text": "Stock Prediction System Powered by Antigravity"
        }
    }
    
    if reasons_text:
        embed["fields"].append({
            "name": "🧠 予測に至った主な要因",
            "value": reasons_text,
            "inline": False
        })
        
    if features_text:
        embed["fields"].append({
            "name": "📊 予測の寄与度 (AI重要度)",
            "value": features_text,
            "inline": False
        })

    discord_data = {
        "username": "AI株価予測アシスタント",
        "avatar_url": "https://cdn-icons-png.flaticon.com/512/1698/1698535.png",
        "embeds": [embed]
    }
    
    try:
        res = requests.post(payload.webhook_url, json=discord_data, timeout=10)
        if res.status_code in [200, 204]:
            return {"status": "success", "message": "Discordに送信しました。"}
        else:
            raise HTTPException(status_code=400, detail=f"Discord Webhook error: {res.text}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to send to Discord: {str(e)}")

# フロントエンドの静的ファイルを配信
frontend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../frontend"))
if os.path.exists(frontend_dir):
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
else:
    print(f"Warning: Frontend directory '{frontend_dir}' not found. API only mode.")

if __name__ == "__main__":
    import uvicorn
    import os
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=False)
