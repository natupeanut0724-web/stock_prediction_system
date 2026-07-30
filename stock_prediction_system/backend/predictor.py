import yfinance as yf
import pandas as pd
import numpy as np
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.preprocessing import StandardScaler
from datetime import datetime, timedelta

class StockPredictor:
    def __init__(self, ticker):
        self.ticker = ticker
        self.us_tickers = ["^GSPC", "^NDX"]  # S&P 500, NASDAQ 100
        self.fx_ticker = "JPY=X"             # USD/JPY
        
        # モデル初期化 (1週間分: T+1 から T+5)
        self.model_t1 = GradientBoostingRegressor(n_estimators=100, random_state=42)
        self.model_t2 = GradientBoostingRegressor(n_estimators=100, random_state=42)
        self.model_t3 = GradientBoostingRegressor(n_estimators=100, random_state=42)
        self.model_t4 = GradientBoostingRegressor(n_estimators=100, random_state=42)
        self.model_t5 = GradientBoostingRegressor(n_estimators=100, random_state=42)
        
        self.scaler = StandardScaler()
        self.is_trained = False
        self.last_close = 0.0

    def calculate_technical_indicators(self, df):
        """
        テクニカル指標の計算
        """
        df = df.copy()
        # 移動平均
        df['SMA_5'] = df['Close'].rolling(window=5).mean()
        df['SMA_25'] = df['Close'].rolling(window=25).mean()
        df['SMA_75'] = df['Close'].rolling(window=75).mean()
        
        # ボリンジャーバンド (25日, 2σ)
        std_25 = df['Close'].rolling(window=25).std()
        df['BB_middle'] = df['SMA_25']
        df['BB_upper'] = df['BB_middle'] + 2 * std_25
        df['BB_lower'] = df['BB_middle'] - 2 * std_25
        
        # RSI (14日)
        delta = df['Close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / (loss + 1e-10)
        df['RSI_14'] = 100 - (100 / (1 + rs))
        
        # MACD (12, 26, 9)
        ema_12 = df['Close'].ewm(span=12, adjust=False).mean()
        ema_26 = df['Close'].ewm(span=26, adjust=False).mean()
        df['MACD'] = ema_12 - ema_26
        df['MACD_signal'] = df['MACD'].ewm(span=9, adjust=False).mean()
        
        # 過去数日間のラグ特徴量と騰落率
        for i in range(1, 4):
            df[f'Close_lag_{i}'] = df['Close'].shift(i)
            df[f'Return_lag_{i}'] = df['Close'].pct_change(i).shift(1)
            
        return df

    def fetch_and_merge_data(self):
        """
        日本株、米国株、為替データを取得し、日付ベースでマージする。
        米国データと為替データは、前日（シフトさせた値）を使用する。
        """
        # 過去5年分のデータを取得
        end_date = datetime.today()
        start_date = end_date - timedelta(days=5*365)
        
        # 1. 日本株データの取得
        jp_df = yf.download(self.ticker, start=start_date, end=end_date, progress=False)
        if jp_df.empty:
            raise ValueError(f"Could not fetch data for ticker: {self.ticker}")
            
        jp_df = jp_df[['Open', 'High', 'Low', 'Close', 'Volume']].copy()
        
        # マルチインデックスの解除（yfinanceの仕様変更対策）
        if isinstance(jp_df.columns, pd.MultiIndex):
            jp_df.columns = jp_df.columns.get_level_values(0)
            
        # 最新日(直前営業日)のデータがNaNの場合、fast_infoで補完
        if not jp_df.empty and pd.isna(jp_df['Close'].iloc[-1]):
            try:
                ticker_obj = yf.Ticker(self.ticker)
                last_p = getattr(ticker_obj.fast_info, 'last_price', None)
                prev_c = getattr(ticker_obj.fast_info, 'previous_close', None)
                if last_p is not None and not pd.isna(last_p):
                    last_idx = jp_df.index[-1]
                    jp_df.loc[last_idx, 'Close'] = float(last_p)
                    open_p = float(prev_c) if prev_c else float(last_p)
                    jp_df.loc[last_idx, 'Open'] = open_p
                    jp_df.loc[last_idx, 'High'] = max(float(last_p), open_p)
                    jp_df.loc[last_idx, 'Low'] = min(float(last_p), open_p)
            except Exception as e:
                print(f"fast_info fallback error for {self.ticker}: {e}")

        jp_df = jp_df.dropna(subset=['Close'])
        self.last_close = float(jp_df['Close'].iloc[-1])
        
        # テクニカル指標の計算
        jp_df = self.calculate_technical_indicators(jp_df)
        
        # 2. 米国株データ・為替データの取得と前処理
        us_data = {}
        for ticker in self.us_tickers:
            df = yf.download(ticker, start=start_date, end=end_date, progress=False)
            if not df.empty:
                if isinstance(df.columns, pd.MultiIndex):
                    df.columns = df.columns.get_level_values(0)
                # 米国市場の前日比騰落率を計算
                us_data[ticker] = df['Close'].pct_change().rename(f"US_{ticker}_return")
                
        fx_df = yf.download(self.fx_ticker, start=start_date, end=end_date, progress=False)
        if not fx_df.empty:
            if isinstance(fx_df.columns, pd.MultiIndex):
                fx_df.columns = fx_df.columns.get_level_values(0)
            us_data['FX'] = fx_df['Close'].pct_change().rename("FX_return")
            
        # 3. データの結合
        merged_df = jp_df.copy()
        
        for name, series in us_data.items():
            # 米国のデータは、日本市場の翌日に影響を及ぼすため、1日分将来にシフトしてマージする
            # (米国の $D$ 日の変動を、日本の $D+1$ 日の特徴量とする)
            shifted_series = series.shift(1)
            merged_df = merged_df.join(shifted_series, how='left')
            
        # 欠損値の補完と削除
        merged_df = merged_df.ffill().dropna()
        
        return merged_df

    def train_models(self, df):
        """
        モデルのトレーニング
        """
        # 特徴量の選択
        features = [
            'Open', 'High', 'Low', 'Close', 'Volume',
            'SMA_5', 'SMA_25', 'SMA_75',
            'BB_middle', 'BB_upper', 'BB_lower', 'RSI_14',
            'MACD', 'MACD_signal',
            'Close_lag_1', 'Close_lag_2', 'Close_lag_3',
            'Return_lag_1', 'Return_lag_2', 'Return_lag_3',
            'US_^GSPC_return', 'US_^NDX_return', 'FX_return'
        ]
        
        # 存在する列のみを特徴量として選択
        features = [f for f in features if f in df.columns]
        
        # ターゲット（1営業日後から5営業日後までの終値）
        y_t1 = df['Close'].shift(-1)
        y_t2 = df['Close'].shift(-2)
        y_t3 = df['Close'].shift(-3)
        y_t4 = df['Close'].shift(-4)
        y_t5 = df['Close'].shift(-5)
        
        # 特徴量 X と ターゲット y の切り出し
        X = df[features]
        
        # モデルごとの有効データの作成と学習 (T+1 〜 T+5)
        valid_idx_t1 = y_t1.dropna().index
        self.model_t1.fit(X.loc[valid_idx_t1], y_t1.dropna())
        
        valid_idx_t2 = y_t2.dropna().index
        self.model_t2.fit(X.loc[valid_idx_t2], y_t2.dropna())
        
        valid_idx_t3 = y_t3.dropna().index
        self.model_t3.fit(X.loc[valid_idx_t3], y_t3.dropna())
        
        valid_idx_t4 = y_t4.dropna().index
        self.model_t4.fit(X.loc[valid_idx_t4], y_t4.dropna())
        
        valid_idx_t5 = y_t5.dropna().index
        self.model_t5.fit(X.loc[valid_idx_t5], y_t5.dropna())
        
        self.features = features
        self.is_trained = True

    def predict(self, sentiment_score=0.0):
        """
        明日 (T+1) から 5営業日後 (T+5) までの株価を予測。
        センチメントスコアによる補正を適用。
        """
        # データを取得して最新行を抽出
        df = self.fetch_and_merge_data()
        
        if not self.is_trained:
            self.train_models(df)
            
        latest_features = df[self.features].iloc[-1:]
        
        # 基本予測の実行 (T+1 〜 T+5)
        pred_t1 = float(self.model_t1.predict(latest_features)[0])
        pred_t2 = float(self.model_t2.predict(latest_features)[0])
        pred_t3 = float(self.model_t3.predict(latest_features)[0])
        pred_t4 = float(self.model_t4.predict(latest_features)[0])
        pred_t5 = float(self.model_t5.predict(latest_features)[0])
        
        # センチメントスコアによる補正ロジックの適用
        # 感情スコア (-1.0 ~ +1.0) に基づいて、日数が進むにつれて補正影響を減衰させる
        sentiment_bias_t1 = sentiment_score * 0.015
        sentiment_bias_t2 = sentiment_score * 0.012
        sentiment_bias_t3 = sentiment_score * 0.009
        sentiment_bias_t4 = sentiment_score * 0.006
        sentiment_bias_t5 = sentiment_score * 0.003
        
        final_t1 = pred_t1 * (1 + sentiment_bias_t1)
        final_t2 = pred_t2 * (1 + sentiment_bias_t2)
        final_t3 = pred_t3 * (1 + sentiment_bias_t3)
        final_t4 = pred_t4 * (1 + sentiment_bias_t4)
        final_t5 = pred_t5 * (1 + sentiment_bias_t5)
        
        # 過去30日間の実際の終値データ（チャート表示用）
        historical_data = []
        hist_subset = df.tail(30)
        for idx, row in hist_subset.iterrows():
            historical_data.append({
                "date": idx.strftime("%Y-%m-%d"),
                "close": float(row["Close"]),
                "open": float(row["Open"]),
                "high": float(row["High"]),
                "low": float(row["Low"])
            })
            
        # 予測の日付を算出（簡易的な算出、土日を考慮）
        last_date = df.index[-1]
        
        def get_next_business_days(start_date, count):
            curr = start_date
            res = []
            while len(res) < count:
                curr += timedelta(days=1)
                # 0=月, 4=金, 5=土, 6=日
                if curr.weekday() < 5:
                    res.append(curr.strftime("%Y-%m-%d"))
            return res
            
        future_dates = get_next_business_days(last_date, 5)

        # --- 予測理由と寄与度の動的生成 ---
        reasons = []
        
        # 1. ニュースセンチメントの影響
        if sentiment_score > 0.2:
            reasons.append(f"最新ニュースの感情分析がポジティブ（スコア: {sentiment_score:.2f}）であり、AIが一時的な買い要因として予測値を最大で約{sentiment_bias_t1*100:.1f}%上方修正しています。")
        elif sentiment_score < -0.2:
            reasons.append(f"関連する経済・個別ニュースにネガティブな感情（スコア: {sentiment_score:.2f}）が検出され、売り懸念として予測値を約{abs(sentiment_bias_t1)*100:.1f}%下方修正しています。")
        else:
            reasons.append("直近の経済ニュースおよび決算センチメントは中立（フラット）であり、特別な価格補正は受けていません。")

        # 2. 米国株式市場の影響
        us_sp = float(latest_features["US_S&P500_change"].iloc[0]) if "US_S&P500_change" in latest_features else 0.0
        us_nas = float(latest_features["US_NASDAQ_change"].iloc[0]) if "US_NASDAQ_change" in latest_features else 0.0
        if us_sp > 0.005 or us_nas > 0.005:
            reasons.append(f"前日の米国株式市場（S&P 500: {us_sp*100:+.2f}%, NASDAQ: {us_nas*100:+.2f}%）の上昇を受け、グローバルなリスクオンの姿勢が日本株への買い圧力（寄与度高）となっています。")
        elif us_sp < -0.005 or us_nas < -0.005:
            reasons.append(f"前日の米国市場の下落（S&P 500: {us_sp*100:+.2f}%, NASDAQ: {us_nas*100:+.2f}%）による警戒感が、日本の寄り付きからの売り要因（寄与度高）となっています。")

        # 3. 為替の影響
        fx_val = float(latest_features["FX_USDJPY_change"].iloc[0]) if "FX_USDJPY_change" in latest_features else 0.0
        if fx_val > 0.003:
            reasons.append(f"為替市場におけるドル高・円安方向（{fx_val*100:+.2f}%）の動きが、輸出銘柄への追い風および日本株全体の支援材料としてモデルに評価されています。")
        elif fx_val < -0.003:
            reasons.append(f"ドル安・円高の進行（{fx_val*100:+.2f}%）により、輸出企業の業績圧迫への懸念が強まり、株価の上値を抑える要因として働いています。")

        # 4. 直近トレンド（自社株モメンタム）
        stock_change = float(latest_features["Stock_prev_change"].iloc[0]) if "Stock_prev_change" in latest_features else 0.0
        if stock_change > 0.015:
            reasons.append(f"この銘柄自体の直近の買いモメンタム（前日比 {stock_change*100:+.2f}%）が強く、順張りトレンドをAIが検知しています。")
        elif stock_change < -0.015:
            reasons.append(f"直近の売り下げトレンド（前日比 {stock_change*100:+.2f}%）による短期的な下落圧力が尾を引いています。")

        # 特徴量重要度の抽出
        importances = self.model_t1.feature_importances_
        feature_importance_map = dict(zip(self.features, importances))
        sorted_importance = sorted(feature_importance_map.items(), key=lambda x: x[1], reverse=True)
        
        feature_labels = {
            "US_S&P500_change": "米国株式市場 (S&P 500)",
            "US_NASDAQ_change": "米国株式市場 (NASDAQ 100)",
            "FX_USDJPY_change": "為替レート (ドル/円)",
            "Stock_prev_change": "自社株の前日比",
            "Stock_MA5_ratio": "5日移動平均乖離率",
            "Stock_MA20_ratio": "20日移動平均乖離率"
        }
        
        top_features = []
        for name, imp in sorted_importance[:3]:
            label = feature_labels.get(name, name)
            top_features.append({
                "name": label,
                "importance": round(float(imp) * 100, 1)
            })

        explanation = {
            "reasons": reasons,
            "top_features": top_features,
            "sentiment_score": round(sentiment_score, 2),
            "sentiment_bias_pct": round(sentiment_bias_t1 * 100, 2)
        }
        
        return {
            "ticker": self.ticker,
            "last_close": self.last_close,
            "predictions": {
                "t1": {
                    "date": future_dates[0],
                    "price": round(final_t1, 1),
                    "change_pct": round(((final_t1 - self.last_close) / self.last_close) * 100, 2)
                },
                "t2": {
                    "date": future_dates[1],
                    "price": round(final_t2, 1),
                    "change_pct": round(((final_t2 - self.last_close) / self.last_close) * 100, 2)
                },
                "t3": {
                    "date": future_dates[2],
                    "price": round(final_t3, 1),
                    "change_pct": round(((final_t3 - self.last_close) / self.last_close) * 100, 2)
                },
                "t4": {
                    "date": future_dates[3],
                    "price": round(final_t4, 1),
                    "change_pct": round(((final_t4 - self.last_close) / self.last_close) * 100, 2)
                },
                "t5": {
                    "date": future_dates[4],
                    "price": round(final_t5, 1),
                    "change_pct": round(((final_t5 - self.last_close) / self.last_close) * 100, 2)
                }
            },
            "historical": historical_data,
            "explanation": explanation
        }

if __name__ == "__main__":
    # トヨタ(7203.T)で動作確認
    print("Testing predictor for 7203.T...")
    predictor = StockPredictor("7203.T")
    result = predictor.predict(sentiment_score=0.5)
    print(f"Last Close: {result['last_close']}")
    print(f"T+1 (Tomorrow): {result['predictions']['t1']['price']} ({result['predictions']['t1']['change_pct']}% / Date: {result['predictions']['t1']['date']})")
    print(f"T+2: {result['predictions']['t2']['price']} ({result['predictions']['t2']['change_pct']}% / Date: {result['predictions']['t2']['date']})")
    print(f"T+3: {result['predictions']['t3']['price']} ({result['predictions']['t3']['change_pct']}% / Date: {result['predictions']['t3']['date']})")
    print(f"T+4: {result['predictions']['t4']['price']} ({result['predictions']['t4']['change_pct']}% / Date: {result['predictions']['t4']['date']})")
    print(f"T+5 (1 Week): {result['predictions']['t5']['price']} ({result['predictions']['t5']['change_pct']}% / Date: {result['predictions']['t5']['date']})")
