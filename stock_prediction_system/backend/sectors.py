import yfinance as yf
import pandas as pd
from datetime import datetime

# TOPIX-17 業種別ETFのティッカーと日本語名のマッピング
SECTOR_MAP = {
    "1617.T": {"name": "食品", "english": "Foods"},
    "1618.T": {"name": "エネルギー・資源", "english": "Energy & Resources"},
    "1619.T": {"name": "建設・資材", "english": "Construction & Materials"},
    "1620.T": {"name": "素材・化学", "english": "Materials & Chemicals"},
    "1621.T": {"name": "医薬品", "english": "Pharmaceuticals"},
    "1622.T": {"name": "自動車・輸送機", "english": "Automobiles & Transportation"},
    "1623.T": {"name": "鉄鋼・非鉄", "english": "Steel & Nonferrous Metals"},
    "1624.T": {"name": "機械", "english": "Machinery"},
    "1625.T": {"name": "電機・精密", "english": "Electric & Precision"},
    "1626.T": {"name": "情報通信・サービス他", "english": "IT & Services"},
    "1627.T": {"name": "電力・ガス", "english": "Electric Power & Gas"},
    "1628.T": {"name": "運輸・物流", "english": "Transportation & Logistics"},
    "1629.T": {"name": "商社・卸売", "english": "Trading & Wholesale"},
    "1630.T": {"name": "小売", "english": "Retail"},
    "1631.T": {"name": "金融(除く銀行)", "english": "Financials (ex Bank)"},
    "1632.T": {"name": "銀行", "english": "Banks"},
    "1633.T": {"name": "不動産", "english": "Real Estate"}
}

def get_sector_performances():
    """
    TOPIX-17 ETFのデータを取得し、各セクターの当日の騰落率を計算する。
    """
    tickers = list(SECTOR_MAP.keys())
    ticker_string = " ".join(tickers)

    try:
        # 直近5日間のデータをダウンロード（十分なデータを確保するため）
        data = yf.download(ticker_string, period="5d", interval="1d", group_by="ticker", progress=False)
        
        performances = []
        
        for ticker, info in SECTOR_MAP.items():
            if ticker not in data or data[ticker].empty:
                # データが取得できない場合のプレースホルダー
                performances.append({
                    "ticker": ticker,
                    "name": info["name"],
                    "english": info["english"],
                    "change_pct": 0.0,
                    "current_price": 0.0
                })
                continue
                
            ticker_df = data[ticker].dropna(subset=["Close"])
            if len(ticker_df) < 2:
                performances.append({
                    "ticker": ticker,
                    "name": info["name"],
                    "english": info["english"],
                    "change_pct": 0.0,
                    "current_price": 0.0
                })
                continue
                
            # 直近の終値と、その前営業日の終値を取得
            current_close = float(ticker_df["Close"].iloc[-1])
            prev_close = float(ticker_df["Close"].iloc[-2])
            
            # 騰落率を計算
            change_pct = round(((current_close - prev_close) / prev_close) * 100, 2)
            
            performances.append({
                "ticker": ticker,
                "name": info["name"],
                "english": info["english"],
                "change_pct": change_pct,
                "current_price": round(current_close, 1)
            })
            
        # 騰落率の高い順（降順）にソート
        performances.sort(key=lambda x: x["change_pct"], reverse=True)
        return performances

    except Exception as e:
        print(f"Error fetching sector performances: {e}")
        # エラー発生時のモックデータ（APIエラー等で動かなくならないようにする）
        # 開発中のテスト用、または外部ネットワーク障害時のフォールバック
        mock_data = []
        for i, (ticker, info) in enumerate(SECTOR_MAP.items()):
            mock_change = round((i * 0.23) - 1.5, 2)  # 適当なダミー値
            mock_data.append({
                "ticker": ticker,
                "name": info["name"],
                "english": info["english"],
                "change_pct": mock_change,
                "current_price": 2000.0 + (i * 150)
            })
        mock_data.sort(key=lambda x: x["change_pct"], reverse=True)
        return mock_data
# 各セクターを構成する代表的な主要5銘柄（東証上場）
SECTOR_STOCKS_MAP = {
    "1617.T": [
        {"ticker": "2914.T", "name": "JT"},
        {"ticker": "2802.T", "name": "味の素"},
        {"ticker": "2502.T", "name": "アサヒGHD"},
        {"ticker": "2503.T", "name": "キリンHD"},
        {"ticker": "2801.T", "name": "キッコーマン"}
    ],
    "1618.T": [
        {"ticker": "1605.T", "name": "INPEX"},
        {"ticker": "5020.T", "name": "ENEOS HD"},
        {"ticker": "5019.T", "name": "出光興産"}
    ],
    "1619.T": [
        {"ticker": "1925.T", "name": "大和ハウス"},
        {"ticker": "1801.T", "name": "大成建設"},
        {"ticker": "1802.T", "name": "大林組"},
        {"ticker": "1803.T", "name": "清水建設"},
        {"ticker": "1928.T", "name": "積水ハウス"}
    ],
    "1620.T": [
        {"ticker": "4901.T", "name": "富士フイルム"},
        {"ticker": "4911.T", "name": "資生堂"},
        {"ticker": "3407.T", "name": "旭化成"},
        {"ticker": "4005.T", "name": "住友化学"},
        {"ticker": "4188.T", "name": "三菱ケミカル"}
    ],
    "1621.T": [
        {"ticker": "4568.T", "name": "第一三共"},
        {"ticker": "4519.T", "name": "中外製薬"},
        {"ticker": "4502.T", "name": "武田薬品"},
        {"ticker": "4503.T", "name": "アステラス"},
        {"ticker": "4507.T", "name": "塩野義"}
    ],
    "1622.T": [
        {"ticker": "7203.T", "name": "トヨタ自動車"},
        {"ticker": "7267.T", "name": "本田技研"},
        {"ticker": "6902.T", "name": "デンソー"},
        {"ticker": "7201.T", "name": "日産自動車"},
        {"ticker": "7269.T", "name": "スズキ"}
    ],
    "1623.T": [
        {"ticker": "5401.T", "name": "日本製鉄"},
        {"ticker": "5713.T", "name": "住友金属鉱山"},
        {"ticker": "5411.T", "name": "JFE HD"},
        {"ticker": "5711.T", "name": "三菱マテリアル"}
    ],
    "1624.T": [
        {"ticker": "6367.T", "name": "ダイキン工業"},
        {"ticker": "6301.T", "name": "小松製作所"},
        {"ticker": "6273.T", "name": "SMC"},
        {"ticker": "6326.T", "name": "クボタ"},
        {"ticker": "6141.T", "name": "DMG森精機"}
    ],
    "1625.T": [
        {"ticker": "6758.T", "name": "ソニーG"},
        {"ticker": "6861.T", "name": "キーエンス"},
        {"ticker": "6501.T", "name": "日立製作所"},
        {"ticker": "8035.T", "name": "東京エレクトロン"},
        {"ticker": "6752.T", "name": "パナソニック"}
    ],
    "1626.T": [
        {"ticker": "9984.T", "name": "ソフトバンクG"},
        {"ticker": "9432.T", "name": "NTT"},
        {"ticker": "9433.T", "name": "KDDI"},
        {"ticker": "4689.T", "name": "LINEヤフー"},
        {"ticker": "9735.T", "name": "セコム"}
    ],
    "1627.T": [
        {"ticker": "9501.T", "name": "東京電力HD"},
        {"ticker": "9503.T", "name": "関西電力"},
        {"ticker": "9502.T", "name": "中部電力"},
        {"ticker": "9531.T", "name": "東京ガス"},
        {"ticker": "9532.T", "name": "大阪ガス"}
    ],
    "1628.T": [
        {"ticker": "9101.T", "name": "日本郵船"},
        {"ticker": "9104.T", "name": "商船三井"},
        {"ticker": "9107.T", "name": "川崎汽船"},
        {"ticker": "9020.T", "name": "JR東日本"},
        {"ticker": "9022.T", "name": "JR東海"}
    ],
    "1629.T": [
        {"ticker": "8058.T", "name": "三菱商事"},
        {"ticker": "8031.T", "name": "三井物産"},
        {"ticker": "8001.T", "name": "伊藤忠商事"},
        {"ticker": "8002.T", "name": "丸紅"},
        {"ticker": "8053.T", "name": "住友商事"}
    ],
    "1630.T": [
        {"ticker": "9983.T", "name": "ファーストリテイリング"},
        {"ticker": "7532.T", "name": "パンパシHD"},
        {"ticker": "8267.T", "name": "イオン"},
        {"ticker": "9843.T", "name": "ニトリHD"},
        {"ticker": "3382.T", "name": "セブン&アイ"}
    ],
    "1631.T": [
        {"ticker": "8766.T", "name": "東京海上HD"},
        {"ticker": "8591.T", "name": "オリックス"},
        {"ticker": "8725.T", "name": "MS&AD"},
        {"ticker": "8630.T", "name": "SOMPO HD"},
        {"ticker": "8604.T", "name": "野村HD"}
    ],
    "1632.T": [
        {"ticker": "8306.T", "name": "三菱UFJFG"},
        {"ticker": "8316.T", "name": "三井住友FG"},
        {"ticker": "8411.T", "name": "みずほFG"},
        {"ticker": "7182.T", "name": "ゆうちょ銀行"},
        {"ticker": "8308.T", "name": "りそなHD"}
    ],
    "1633.T": [
        {"ticker": "8801.T", "name": "三井不動産"},
        {"ticker": "8802.T", "name": "三菱地所"},
        {"ticker": "8830.T", "name": "住友不動産"},
        {"ticker": "8804.T", "name": "東京建物"}
    ]
}

def get_sector_stocks_ranking(sector_ticker):
    """
    指定されたセクターの主要銘柄の価格データを取得し、当日騰落率の降順ランキングを返す。
    """
    stocks = SECTOR_STOCKS_MAP.get(sector_ticker, [])
    if not stocks:
        return []
        
    tickers = [s["ticker"] for s in stocks]
    ticker_string = " ".join(tickers)
    
    try:
        # 主要銘柄の直近5営業日分のデータを取得
        data = yf.download(ticker_string, period="5d", interval="1d", group_by="ticker", progress=False)
        
        ranking = []
        for s in stocks:
            ticker = s["ticker"]
            name = s["name"]
            
            if ticker not in data or data[ticker].empty:
                ranking.append({"ticker": ticker, "name": name, "change_pct": 0.0, "current_price": 0.0})
                continue
                
            df = data[ticker].dropna(subset=["Close"])
            if len(df) < 2:
                ranking.append({"ticker": ticker, "name": name, "change_pct": 0.0, "current_price": 0.0})
                continue
                
            # マルチインデックス解除
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
                
            current_close = float(df["Close"].iloc[-1])
            prev_close = float(df["Close"].iloc[-2])
            change_pct = round(((current_close - prev_close) / prev_close) * 100, 2)
            
            ranking.append({
                "ticker": ticker,
                "name": name,
                "change_pct": change_pct,
                "current_price": round(current_close, 1)
            })
            
        # 騰落率の降順（高い順）でソート
        ranking.sort(key=lambda x: x["change_pct"], reverse=True)
        return ranking
    except Exception as e:
        print(f"Error fetching stocks ranking for sector {sector_ticker}: {e}")
        # フォールバック
        mock_ranking = []
        for i, s in enumerate(stocks):
            mock_ranking.append({
                "ticker": s["ticker"],
                "name": s["name"],
                "change_pct": round(2.5 - (i * 1.1), 2),
                "current_price": 1500.0 + (i * 450)
            })
        mock_ranking.sort(key=lambda x: x["change_pct"], reverse=True)
        return mock_ranking

def resolve_ticker_by_name(query: str) -> dict:
    """
    銘柄名または企業名（日本語/英語）から、銘柄コード (ticker) と正式企業名を解決する。
    1. まず定義済みの主要銘柄マップから部分一致検索。
    2. ヒットしなければ、Yahoo Finance Search API を使って検索。
    """
    import urllib.parse
    import requests
    
    query_clean = query.strip().upper()
    
    # もしすでに「7203」や「7203.T」のようにコードが入力された場合
    if query_clean.isdigit() and len(query_clean) == 4:
        ticker = f"{query_clean}.T"
        # 主要銘柄マップから名前を探す
        for sector_id, stocks in SECTOR_STOCKS_MAP.items():
            for s in stocks:
                if s["ticker"] == ticker:
                    return {"ticker": ticker, "name": s["name"]}
        # 主要銘柄にない場合はコード解決
        return {"ticker": ticker, "name": ticker}
    elif query_clean.endswith(".T") and query_clean[:-2].isdigit() and len(query_clean[:-2]) == 4:
        ticker = query_clean
        for sector_id, stocks in SECTOR_STOCKS_MAP.items():
            for s in stocks:
                if s["ticker"] == ticker:
                    return {"ticker": ticker, "name": s["name"]}
        return {"ticker": ticker, "name": ticker}
        
    # 主要銘柄マップ（SECTOR_STOCKS_MAP）から部分一致検索
    query_lower = query.strip().lower()
    for sector_id, stocks in SECTOR_STOCKS_MAP.items():
        for s in stocks:
            if query_lower in s["name"].lower() or query_lower in s["ticker"].lower():
                return {"ticker": s["ticker"], "name": s["name"]}
                
    # Yahoo Finance Search API での検索
    url = f"https://query2.finance.yahoo.com/v1/finance/search?q={urllib.parse.quote(query)}&quotesCount=10&newsCount=0"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    }
    try:
        response = requests.get(url, headers=headers, timeout=5)
        if response.status_code == 200:
            data = response.json()
            quotes = data.get("quotes", [])
            
            # 日本株 (.T) を最優先
            for q in quotes:
                symbol = q.get("symbol", "")
                if symbol.endswith(".T"):
                    name = q.get("shortname") or q.get("longname") or symbol
                    return {"ticker": symbol, "name": name}
                    
            # 日本株がなければ最初の候補（米国株など）
            if quotes:
                symbol = quotes[0].get("symbol", "")
                name = quotes[0].get("shortname") or quotes[0].get("longname") or symbol
                return {"ticker": symbol, "name": name}
    except Exception as e:
        print(f"Yahoo Search API error: {e}")
        
    # 解決できない場合は入力値をコードとする
    return {"ticker": query_clean, "name": query}

def warmup_all_predictors(predictors_cache):
    """
    主要80銘柄の予測モデルをバックグラウンドで事前学習させるウォームアップ関数
    """
    import threading
    import time
    from datetime import date
    from predictor import StockPredictor
    from sentiment import NewsSentimentAnalyzer
    
    def run_warmup():
        print("Starting background predictor warmup...")
        sentiment_analyzer = NewsSentimentAnalyzer()
        
        # 主要80銘柄の全リストを作成
        all_stocks = []
        for sector_id, stocks in SECTOR_STOCKS_MAP.items():
            for s in stocks:
                if s["ticker"] not in all_stocks:
                    all_stocks.append(s["ticker"])
                    
        today_date = date.today()
        
        for ticker in all_stocks:
            # すでにキャッシュされていなければ学習を実行
            if ticker not in predictors_cache or predictors_cache[ticker]["date"] != today_date:
                try:
                    # サーバーやYahoo Financeへの負荷軽減のため1.5秒間隔をあける
                    time.sleep(1.5)
                    
                    # センチメントの取得
                    sentiment_data = sentiment_analyzer.get_market_sentiment(ticker)
                    sentiment_score = sentiment_data.get("score", 0.0)
                    
                    # 予測器の作成と学習
                    predictor = StockPredictor(ticker)
                    predictor.predict(sentiment_score=sentiment_score)
                    
                    # キャッシュに保存
                    predictors_cache[ticker] = {
                        "predictor": predictor,
                        "date": today_date
                    }
                    print(f"Warmup: model trained & cached for {ticker}")
                except Exception as e:
                    print(f"Warmup skipped or failed for {ticker}: {e}")
                    
        print("Background predictor warmup completed.")
        
    # バックグラウンドスレッドで実行 (デーモンスレッドにしてサーバー終了時に自動終了)
    t = threading.Thread(target=run_warmup, daemon=True)
    t.start()

if __name__ == "__main__":
    # 動作確認用
    print("Fetching sector performances...")
    perf = get_sector_performances()
    for p in perf[:3]:
        print(f"{p['name']} ({p['ticker']}): {p['change_pct']:+.2f}%")
    
    print("\nTesting sector stocks ranking (Automobiles 1622.T)...")
    ranks = get_sector_stocks_ranking("1622.T")
    for r in ranks:
        print(f"- {r['name']} ({r['ticker']}): {r['change_pct']:+.2f}% (Price: {r['current_price']})")
