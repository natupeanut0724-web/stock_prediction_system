import feedparser
import re
from datetime import datetime
import urllib.parse

# 簡易的な経済・株価用日本語極性辞書（キーワードリスト）
POSITIVE_WORDS = [
    "上昇", "好決算", "上方修正", "最高益", "黒字", "反発", "拡大", "提携", "買収", "好調",
    "増益", "増配", "堅調", "進展", "合意", "成長", "復調", "最高値", "急騰", "買われる",
    "上振れ", "買材料", "強含み", "上回る", "売り上げ増", "改善", "黒字化", "黒字転換"
]

NEGATIVE_WORDS = [
    "下落", "赤字", "下方修正", "減益", "縮小", "暴落", "懸念", "不振", "減配", "反落",
    "警戒", "悪化", "後退", "懸念", "摩擦", "低迷", "急落", "売られる", "下振れ", "下回る",
    "減収", "赤字転換", "赤字転落", "弱含み", "下押し", "嫌気", "手控え", "売り材料"
]

# RSSフィードのリスト（Yahooビジネス、ロイターなどの経済ニュース）
RSS_FEEDS = [
    "https://news.yahoo.co.jp/rss/categories/business.xml",
    "https://news.yahoo.co.jp/rss/topics/business.xml"
]

class NewsSentimentAnalyzer:
    def __init__(self):
        self.cached_news = []
        self.last_fetch_time = None
        self.positive_pattern = re.compile("|".join(POSITIVE_WORDS))
        self.negative_pattern = re.compile("|".join(NEGATIVE_WORDS))

    def fetch_latest_news(self, force=False):
        """
        RSSフィードから最新の経済ニュースを取得する。
        1日4回の取得をシミュレートするため、キャッシュ（1時間有効）を利用する。
        """
        now = datetime.now()
        # キャッシュが有効な場合はキャッシュを返す（force=Trueで強制更新）
        if not force and self.last_fetch_time and (now - self.last_fetch_time).total_seconds() < 3600:
            return self.cached_news

        all_entries = []
        seen_titles = set()

        for url in RSS_FEEDS:
            try:
                feed = feedparser.parse(url)
                for entry in feed.entries:
                    title = entry.get("title", "")
                    if title and title not in seen_titles:
                        seen_titles.add(title)
                        summary = entry.get("summary", "")
                        published = entry.get("published", "")
                        link = entry.get("link", "")
                        
                        all_entries.append({
                            "title": title,
                            "summary": summary,
                            "published": published,
                            "link": link
                        })
            except Exception as e:
                print(f"Error fetching RSS from {url}: {e}")

        # 日付順（新しい順）に並び替え
        self.cached_news = all_entries[:30]  # 最新30件を保持
        self.last_fetch_time = now
        return self.cached_news

    def analyze_sentiment(self, text):
        """
        テキストの感情分析を行い、-1.0から+1.0のスコアを返す。
        """
        if not text:
            return 0.0

        pos_count = len(self.positive_pattern.findall(text))
        neg_count = len(self.negative_pattern.findall(text))

        total = pos_count + neg_count
        if total == 0:
            return 0.0

        # スコアの算出: (ポジティブ数 - ネガティブ数) / 総極性単語数
        score = (pos_count - neg_count) / total
        return round(score, 2)

    def get_market_sentiment(self, ticker=None):
        """
        市場全体のニュース、または特定銘柄に関するニュースのセンチメントを集計する。
        """
        news_list = self.fetch_latest_news()
        
        # 銘柄名に関連するニュースのフィルタリング（もし指定があれば）
        # ※簡易的に銘柄コードや一般的な日本語銘柄名でフィルターする
        relevant_news = []
        if ticker:
            # yfinanceのティッカー（例: 7203.T）から数字部分を抽出
            ticker_num = ticker.split(".")[0]
            for n in news_list:
                # ニュース本文やタイトルに銘柄番号が含まれるか、あるいは銘柄に関係しそうな経済ニュース
                if ticker_num in n["title"] or ticker_num in n["summary"]:
                    relevant_news.append(n)
            
            # 関連ニュースが少なすぎる場合は市場全体ニュースをフォールバックとして使う
            if len(relevant_news) < 3:
                relevant_news = news_list[:10]
        else:
            relevant_news = news_list

        if not relevant_news:
            return {
                "score": 0.0,
                "label": "ニュートラル",
                "news_count": 0,
                "details": []
            }

        total_score = 0.0
        details = []

        for n in relevant_news:
            score = self.analyze_sentiment(n["title"] + " " + n["summary"])
            total_score += score
            
            # 個別ニュースの分類
            if score > 0.1:
                label = "ポジティブ"
            elif score < -0.1:
                label = "ネガティブ"
            else:
                label = "ニュートラル"

            # 決算関連かどうかのフラグ
            is_earnings = any(w in (n["title"] + " " + n["summary"]) for w in ["決算", "業績", "上方修正", "下方修正"])

            details.append({
                "title": n["title"],
                "published": n["published"],
                "link": n["link"],
                "score": score,
                "label": label,
                "is_earnings": is_earnings
            })

        avg_score = round(total_score / len(relevant_news), 3)
        
        if avg_score > 0.05:
            market_label = "強気 (Bullish)"
        elif avg_score < -0.05:
            market_label = "弱気 (Bearish)"
        else:
            market_label = "ニュートラル (Neutral)"

        return {
            "score": avg_score,
            "label": market_label,
            "news_count": len(relevant_news),
            "details": details[:10] # 上位10件のみ返す
        }

if __name__ == "__main__":
    # 動作確認用
    analyzer = NewsSentimentAnalyzer()
    sentiment = analyzer.get_market_sentiment()
    print(f"Market Sentiment: {sentiment['label']} (Score: {sentiment['score']})")
    for n in sentiment['details'][:3]:
        print(f"- [{n['label']}] {n['title']} (Score: {n['score']})")
