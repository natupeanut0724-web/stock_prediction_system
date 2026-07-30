const API_BASE_URL = `${window.location.origin}/api`;
let stockChart = null;
let currentPredictionData = null; // 現在表示中の予測データを保持

// ドキュメントロード時の初期化
document.addEventListener("DOMContentLoaded", () => {
    fetchSectors();
    fetchNews();

    // ニュースとセンチメントの自動更新 (1時間ごと = 1日24回)
    setInterval(() => {
        fetchNews();
        fetchSectors();
    }, 3600000);

    // 検索フォームのサブミット制御
    const searchForm = document.getElementById("search-form");
    if (searchForm) {
        searchForm.addEventListener("submit", (e) => {
            e.preventDefault();
            const tickerInput = document.getElementById("ticker-input").value;
            if (tickerInput) {
                executePrediction(tickerInput);
            }
        });
    }
});

// 東証セクター騰落率の取得と描画
async function fetchSectors() {
    const sectorList = document.getElementById("sector-list");
    try {
        const response = await fetch(`${API_BASE_URL}/sectors`);
        const result = await response.json();
        
        if (result.status === "success") {
            sectorList.innerHTML = "";
            result.data.forEach(sector => {
                const item = document.createElement("div");
                item.className = "sector-item";
                item.style.cursor = "pointer";
                
                const isUp = sector.change_pct >= 0;
                const changeClass = isUp ? "pct-up" : "pct-down";
                const plusSign = isUp ? "+" : "";
                
                // ヒートマップバーの幅と色の調整
                // 最大騰落幅を 3% と仮定して割合を計算
                const maxRange = 3.0;
                const absChange = Math.min(Math.abs(sector.change_pct), maxRange);
                const barWidth = (absChange / maxRange) * 100;
                const barColor = isUp ? "var(--bullish-green)" : "var(--bearish-red)";
                const barAlign = isUp ? "left" : "right";
                
                item.innerHTML = `
                    <div class="sector-info">
                        <span class="sector-name">${sector.name} <span style="font-size:0.7rem; color:var(--text-secondary);">${sector.ticker.split('.')[0]}</span></span>
                        <span class="sector-pct ${changeClass}">${plusSign}${sector.change_pct}%</span>
                    </div>
                    <div class="sector-bar-outer">
                        <div class="sector-bar-inner" style="
                            width: ${barWidth}%; 
                            background-color: ${barColor}; 
                            margin-${barAlign}: auto; 
                            margin-${barAlign === 'left' ? 'right' : 'left'}: 0;
                        "></div>
                    </div>
                `;
                
                // クリックでセクター主要銘柄ランキングを表示
                item.addEventListener("click", () => {
                    document.querySelectorAll(".sector-item").forEach(el => el.style.borderColor = "var(--border-color)");
                    item.style.borderColor = "var(--accent-blue)";
                    showSectorRanking(sector.ticker, sector.name);
                });
                
                sectorList.appendChild(item);
            });
        }
    } catch (error) {
        console.error("Error fetching sectors:", error);
        sectorList.innerHTML = "<div class='error-text'>セクター情報の取得に失敗しました</div>";
    }
}

// 指定されたセクターの主要銘柄ランキングの取得と表示
async function showSectorRanking(sectorTicker, sectorName) {
    const panel = document.getElementById("sector-ranking-panel");
    const grid = document.getElementById("ranking-stocks-grid");
    const predGrid = document.getElementById("prediction-stocks-grid");
    const title = document.getElementById("selected-sector-title");
    
    title.innerText = sectorName;
    grid.innerHTML = `
        <div class="loading-spinner">
            <i class="fa-solid fa-circle-notch fa-spin"></i> 実績取得中...
        </div>
    `;
    predGrid.innerHTML = `
        <div class="loading-spinner">
            <i class="fa-solid fa-circle-notch fa-spin"></i> AI分析中...
        </div>
    `;
    panel.style.display = "block";
    
    // 1. 実績ランキングのフェッチ
    try {
        const response = await fetch(`${API_BASE_URL}/sector_stocks?sector=${encodeURIComponent(sectorTicker)}`);
        const result = await response.json();
        
        if (result.status === "success") {
            grid.innerHTML = "";
            result.data.forEach(stock => {
                const card = document.createElement("div");
                const isUp = stock.change_pct >= 0;
                const cardClass = isUp ? "ranking-stock-card bullish-card" : "ranking-stock-card bearish-card";
                const pctColor = isUp ? "var(--bullish-green)" : "var(--bearish-red)";
                const plusSign = isUp ? "+" : "";
                
                card.className = cardClass;
                card.innerHTML = `
                    <div>
                        <span class="ranking-stock-name">${stock.name}</span>
                        <span class="ranking-stock-ticker">${stock.ticker.split('.')[0]}</span>
                    </div>
                    <span class="ranking-stock-pct" style="color: ${pctColor}">${plusSign}${stock.change_pct}%</span>
                `;
                
                card.addEventListener("click", () => {
                    document.getElementById("ticker-input").value = stock.ticker.split('.')[0];
                    executePrediction(stock.ticker);
                    window.scrollTo({ top: 0, behavior: 'smooth' });
                });
                
                grid.appendChild(card);
            });
        }
    } catch (error) {
        console.error("Error fetching sector stocks:", error);
        grid.innerHTML = "<div class='error-text'>実績の取得に失敗しました</div>";
    }

    // 2. AI予測最大上昇率ベスト3のフェッチ
    try {
        const response = await fetch(`${API_BASE_URL}/sector_predict_ranking?sector=${encodeURIComponent(sectorTicker)}`);
        const result = await response.json();
        
        if (result.status === "success") {
            predGrid.innerHTML = "";
            result.data.forEach(stock => {
                const card = document.createElement("div");
                const isUp = stock.max_change_pct >= 0;
                const cardClass = isUp ? "ranking-stock-card bullish-card" : "ranking-stock-card bearish-card";
                const pctColor = isUp ? "var(--bullish-green)" : "var(--bearish-red)";
                const plusSign = isUp ? "+" : "";
                
                card.className = cardClass;
                card.innerHTML = `
                    <div>
                        <span class="ranking-stock-name">${stock.name}</span>
                        <span class="ranking-stock-ticker">${stock.ticker.split('.')[0]} <span style="font-size:0.7rem; color:var(--text-secondary);">(${stock.best_day})</span></span>
                    </div>
                    <span class="ranking-stock-pct" style="color: ${pctColor}">${plusSign}${stock.max_change_pct}%</span>
                `;
                
                card.addEventListener("click", () => {
                    document.getElementById("ticker-input").value = stock.ticker.split('.')[0];
                    executePrediction(stock.ticker);
                    window.scrollTo({ top: 0, behavior: 'smooth' });
                });
                
                predGrid.appendChild(card);
            });
        }
    } catch (error) {
        console.error("Error fetching sector prediction ranking:", error);
        predGrid.innerHTML = "<div class='error-text'>AI予測の取得に失敗しました</div>";
    }
}

// 市場ニュースと全体センチメントの取得
async function fetchNews(ticker = null) {
    const newsList = document.getElementById("news-list");
    const url = ticker ? `${API_BASE_URL}/news?ticker=${encodeURIComponent(ticker)}` : `${API_BASE_URL}/news`;
    
    try {
        const response = await fetch(url);
        const result = await response.json();
        
        if (result.status === "success") {
            // 1. センチメントゲージの更新
            updateSentimentGauge(result.data);
            
            // 2. ニュースリストの描画
            newsList.innerHTML = "";
            if (result.data.details.length === 0) {
                newsList.innerHTML = "<div class='no-news'>関連ニュースが見つかりませんでした</div>";
                return;
            }
            
            result.data.details.forEach(news => {
                const card = document.createElement("a");
                card.href = news.link;
                card.target = "_blank";
                card.className = "news-card";
                
                // バッジタイプ
                const badgeText = news.is_earnings ? "決算情報" : "株式市況";
                const badgeClass = news.is_earnings ? "earnings" : "market";
                
                // センチメント表示
                let sentimentColor = "var(--text-secondary)";
                let sentimentText = "ニュートラル";
                if (news.score > 0.1) {
                    sentimentColor = "var(--bullish-green)";
                    sentimentText = "ポジティブ";
                } else if (news.score < -0.1) {
                    sentimentColor = "var(--bearish-red)";
                    sentimentText = "ネガティブ";
                }
                
                // 日付の簡易フォーマット
                const dateStr = news.published ? news.published.substring(5, 16) : "不明";

                card.innerHTML = `
                    <div class="news-meta">
                        <span class="news-badge ${badgeClass}">${badgeText}</span>
                        <span class="news-sentiment" style="color: ${sentimentColor}">
                            <span class="news-sentiment-dot" style="background-color: ${sentimentColor}"></span>
                            ${sentimentText} (${news.score > 0 ? '+' : ''}${news.score})
                        </span>
                    </div>
                    <div class="news-title">${news.title}</div>
                    <div class="news-footer">
                        <span>${dateStr}</span>
                    </div>
                `;
                newsList.appendChild(card);
            });
        }
    } catch (error) {
        console.error("Error fetching news:", error);
        newsList.innerHTML = "<div class='error-text'>ニュースの取得に失敗しました</div>";
    }
}

// センチメントメーターの更新
function updateSentimentGauge(data) {
    const scoreVal = document.getElementById("sentiment-score-val");
    const scoreLbl = document.getElementById("sentiment-score-lbl");
    const circle = document.getElementById("sentiment-circle");
    const bar = document.getElementById("sentiment-bar");
    
    const score = data.score;
    scoreVal.innerText = (score > 0 ? "+" : "") + score.toFixed(2);
    scoreLbl.innerText = data.label;
    
    // スコア -1.0 ~ +1.0 を 0% ~ 100% にマッピング
    const percentage = ((score + 1.0) / 2.0) * 100;
    bar.style.width = `${percentage}%`;
    
    // 円の外枠色をスコアに応じてクラス分け
    circle.classList.remove("bullish", "bearish");
    if (score > 0.05) {
        circle.classList.add("bullish");
        scoreVal.style.color = "var(--bullish-green)";
    } else if (score < -0.05) {
        circle.classList.add("bearish");
        scoreVal.style.color = "var(--bearish-red)";
    } else {
        scoreVal.style.color = "var(--text-primary)";
    }
}

// 株価予測の実行
async function executePrediction(ticker) {
    // 銘柄コードを整形 (日本株で末尾が数字4桁なら .T を付加)
    let processedTicker = ticker.trim().toUpperCase();
    if (/^\d{4}$/.test(processedTicker)) {
        processedTicker = processedTicker + ".T";
    }
    
    const chartCanvas = document.getElementById("stock-chart");
    const chartPlaceholder = document.getElementById("chart-placeholder");
    const summaryDiv = document.getElementById("prediction-summary");
    const explanationPanel = document.getElementById("explanation-panel");
    
    // UIの初期化
    summaryDiv.style.display = "none";
    chartCanvas.style.display = "none";
    if (explanationPanel) {
        explanationPanel.style.display = "none";
    }
    
    chartPlaceholder.innerHTML = `
        <div class="loading-spinner">
            <i class="fa-solid fa-brain fa-spin" style="font-size: 2.5rem; color: var(--accent-blue);"></i>
            <p>AIが特徴量を生成し、株価予測モデルを学習中...</p>
            <p class="sub-placeholder">※初回や長期間未アクセスの銘柄は、学習完了まで10〜15秒ほどかかる場合があります。</p>
        </div>
    `;
    chartPlaceholder.style.display = "flex";

    try {
        const response = await fetch(`${API_BASE_URL}/predict?ticker=${encodeURIComponent(processedTicker)}`);
        if (!response.ok) {
            throw new Error("APIレスポンスエラー");
        }
        const result = await response.json();
        
        if (result.status === "success") {
            currentPredictionData = result.prediction; // 予測データを保持
            
            // ニュースとセンチメントもこの銘柄のデータに更新される
            updateSentimentGauge(result.sentiment);
            fetchNews(result.prediction.ticker); // 特定銘柄ニュースに更新
            
            // 予測要約表示の更新
            displayPredictionSummary(result.prediction);
            
            // チャートの描画
            drawChart(result.prediction);
            
            // AI予測の根拠と要因の表示
            displayExplanation(result.prediction.explanation);
            
            // 検索窓の入力を解決された正式名称に更新
            if (result.prediction.company_name) {
                document.getElementById("ticker-input").value = result.prediction.company_name;
            }
            
            chartPlaceholder.style.display = "none";
            chartCanvas.style.display = "block";
        }
    } catch (error) {
        console.error("Prediction failed:", error);
        chartPlaceholder.innerHTML = `
            <i class="fa-solid fa-circle-exclamation placeholder-icon" style="color: var(--bearish-red);"></i>
            <p>予測の実行に失敗しました。</p>
            <p class="sub-placeholder">銘柄コードが正しいか確認してください。（日本株は 7203.T のように入力するか、数字4桁を入力してください）</p>
        `;
    }
}

// AI予測の根拠と要因の表示
function displayExplanation(explanation) {
    const panel = document.getElementById("explanation-panel");
    const reasonsList = document.getElementById("explanation-reasons");
    const factorsList = document.getElementById("explanation-factors-list");
    
    if (!panel || !explanation) return;
    
    // 理由テキストの追加
    reasonsList.innerHTML = "";
    explanation.reasons.forEach(reason => {
        const li = document.createElement("li");
        li.innerText = reason;
        reasonsList.appendChild(li);
    });
    
    // 主要指標寄与度の追加
    factorsList.innerHTML = "";
    explanation.top_features.forEach(feat => {
        const item = document.createElement("div");
        item.className = "factor-item";
        item.innerHTML = `
            <div class="factor-info">
                <span class="factor-name">${feat.name}</span>
                <span class="factor-val">${feat.importance}%</span>
            </div>
            <div class="factor-bar-outer">
                <div class="factor-bar-inner" style="width: ${feat.importance}%;"></div>
            </div>
        `;
        factorsList.appendChild(item);
    });
    
    panel.style.display = "block";
}

// 予測データをDiscord Webhook経由で送信
async function sendPredictionToDiscord() {
    if (!currentPredictionData) {
        alert("送信する予測データがありません。先に銘柄予測を実行してください。");
        return;
    }
    
    let webhookUrl = localStorage.getItem("discord_webhook_url");
    
    // Webhook URLが登録されていない場合、またはユーザーが再設定したい場合のために確認
    const changeUrl = webhookUrl ? confirm("登録済みのDiscord Webhook URLに送信しますか？\n（[キャンセル]を押すと新しいWebhook URLを登録できます）") === false : true;
    
    if (changeUrl) {
        const inputUrl = prompt("送信先のDiscord Webhook URLを入力してください：\n（もう一つのアンチグラビティが稼働しているDiscordチャンネルのWebhookを設定してください）");
        if (!inputUrl) return; // キャンセルされた場合
        if (!inputUrl.startsWith("https://discord.com/api/webhooks/")) {
            alert("無効なDiscord Webhook URLです。URLは 'https://discord.com/api/webhooks/' で始まる必要があります。");
            return;
        }
        webhookUrl = inputUrl.trim();
        localStorage.setItem("discord_webhook_url", webhookUrl);
    }
    
    const btn = document.getElementById("discord-send-btn");
    const originalText = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> 送信中...`;
    
    try {
        const response = await fetch(`${API_BASE_URL}/send_discord`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                webhook_url: webhookUrl,
                ticker: currentPredictionData.ticker,
                company_name: currentPredictionData.company_name || currentPredictionData.ticker,
                last_close: currentPredictionData.last_close,
                predictions: currentPredictionData.predictions,
                explanation: currentPredictionData.explanation
            })
        });
        
        const result = await response.json();
        if (response.ok && result.status === "success") {
            btn.innerHTML = `<i class="fa-solid fa-check"></i> 送信完了！`;
            btn.style.background = "var(--bullish-green)";
            setTimeout(() => {
                btn.innerHTML = originalText;
                btn.style.background = "";
                btn.disabled = false;
            }, 3000);
        } else {
            throw new Error(result.detail || "送信に失敗しました");
        }
    } catch (error) {
        console.error("Discord send failed:", error);
        alert(`Discordへの送信に失敗しました：\n${error.message}`);
        btn.innerHTML = originalText;
        btn.disabled = false;
    }
}

// 予測結果サマリーの表示
function displayPredictionSummary(data) {
    const summaryDiv = document.getElementById("prediction-summary");
    const displayName = data.company_name ? `${data.company_name} [${data.ticker.split('.')[0]}]` : data.ticker;
    document.getElementById("stock-name").innerText = displayName;
    document.getElementById("current-price").innerText = `¥${data.last_close.toLocaleString()}`;
    
    // T+1 から T+5 までのカードを更新
    updateCard("t1", data.predictions.t1);
    updateCard("t2", data.predictions.t2);
    updateCard("t3", data.predictions.t3);
    updateCard("t4", data.predictions.t4);
    updateCard("t5", data.predictions.t5);
    
    summaryDiv.style.display = "block";
}

function updateCard(id, predData) {
    const card = document.getElementById(`card-${id}`);
    if (!card || !predData) return; // 要素またはデータがなければ処理をスキップ（キャッシュの競合対策）
    
    const priceEl = document.getElementById(`price-${id}`);
    const changeEl = document.getElementById(`change-${id}`);
    const directionEl = document.getElementById(`direction-${id}`);
    
    if (priceEl) {
        priceEl.innerText = `¥${predData.price.toLocaleString()}`;
    }
    
    const isUp = predData.change_pct >= 0;
    const plusSign = isUp ? "+" : "";
    
    if (changeEl) {
        changeEl.innerText = `${plusSign}${predData.change_pct}%`;
    }
    
    card.classList.remove("bullish", "bearish");
    if (directionEl) {
        if (isUp) {
            card.classList.add("bullish");
            directionEl.innerHTML = `<i class="fa-solid fa-arrow-trend-up"></i>`;
        } else {
            card.classList.add("bearish");
            directionEl.innerHTML = `<i class="fa-solid fa-arrow-trend-down"></i>`;
        }
    }
}

// Chart.jsによる複合チャートの描画
function drawChart(data) {
    const ctx = document.getElementById("stock-chart").getContext("2d");
    
    // 既存のチャートがあれば破棄
    if (stockChart) {
        stockChart.destroy();
    }
    
    const historical = data.historical;
    const t1 = data.predictions.t1;
    const t2 = data.predictions.t2;
    const t3 = data.predictions.t3;
    const t4 = data.predictions.t4;
    const t5 = data.predictions.t5;
    
    // ラベルの準備 (過去データの日付 + 予測5日分)
    const labels = historical.map(d => d.date.substring(5)); // MM-DD
    labels.push(t1.date.substring(5) + " (明日)");
    labels.push(t2.date.substring(5));
    labels.push(t3.date.substring(5));
    labels.push(t4.date.substring(5));
    labels.push(t5.date.substring(5) + " (1週間後)");
    
    // データセットの準備
    // 1. 過去のデータ系列 (予測期間5日分はnull)
    const histPrices = historical.map(d => d.close);
    const histData = [...histPrices, null, null, null, null, null];
    
    // 2. 予測のデータ系列 (過去の最終データ点から開始し、その後T1〜T5の予測値をセット)
    const lastHistPrice = histPrices[histPrices.length - 1];
    const predData = Array(historical.length - 1).fill(null);
    predData.push(lastHistPrice); // 過去の最後と接続
    predData.push(t1.price);
    predData.push(t2.price);
    predData.push(t3.price);
    predData.push(t4.price);
    predData.push(t5.price);
    
    stockChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [
                {
                    label: '実績値 (終値)',
                    data: histData,
                    borderColor: '#0066ff', /* 白背景に映える鮮やかなロイヤルブルーに変更 */
                    backgroundColor: 'rgba(0, 102, 255, 0.05)',
                    borderWidth: 3,
                    pointRadius: 2,
                    pointHoverRadius: 6,
                    fill: true,
                    tension: 0.15
                },
                {
                    label: 'AI予測値',
                    data: predData,
                    borderColor: 'rgba(138, 43, 226, 1)',
                    backgroundColor: 'transparent',
                    borderWidth: 3,
                    borderDash: [6, 4], // 点線表示
                    pointRadius: 6,
                    pointHoverRadius: 8,
                    pointBackgroundColor: (context) => {
                        // 予測のポイントの色分け (前日比で上昇なら緑、下落なら赤)
                        const index = context.dataIndex;
                        const histLen = historical.length;
                        if (index === histLen) {
                            return t1.price >= lastHistPrice ? '#00cc66' : '#ff3333';
                        } else if (index === histLen + 1) {
                            return t2.price >= t1.price ? '#00cc66' : '#ff3333';
                        } else if (index === histLen + 2) {
                            return t3.price >= t2.price ? '#00cc66' : '#ff3333';
                        } else if (index === histLen + 3) {
                            return t4.price >= t3.price ? '#00cc66' : '#ff3333';
                        } else if (index === histLen + 4) {
                            return t5.price >= t4.price ? '#00cc66' : '#ff3333';
                        }
                        return 'rgba(138, 43, 226, 1)';
                    },
                    pointBorderColor: '#ffffff',
                    pointBorderWidth: 2,
                    tension: 0.1
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    labels: {
                        color: '#24292f', /* 白背景用のダークグレー */
                        font: {
                            family: 'var(--font-outfit)',
                            size: 12
                        }
                    }
                },
                tooltip: {
                    mode: 'index',
                    intersect: false,
                    backgroundColor: 'rgba(10, 14, 23, 0.95)',
                    titleColor: '#00f0ff',
                    bodyColor: '#ffffff',
                    borderColor: 'rgba(255, 255, 255, 0.1)',
                    borderWidth: 1,
                    titleFont: { family: 'var(--font-outfit)' },
                    bodyFont: { family: 'var(--font-outfit)' }
                }
            },
            scales: {
                x: {
                    grid: {
                        color: 'rgba(0, 0, 0, 0.05)' /* 白背景用の薄いグリッド線 */
                    },
                    ticks: {
                        color: '#57606a', /* 白背景用の文字色 */
                        font: { family: 'var(--font-outfit)', size: 10 }
                    }
                },
                y: {
                    grid: {
                        color: 'rgba(0, 0, 0, 0.05)' /* 白背景用の薄いグリッド線 */
                    },
                    ticks: {
                        color: '#57606a', /* 白背景用の文字色 */
                        font: { family: 'var(--font-outfit)' },
                        callback: function(value) {
                            return '¥' + value.toLocaleString();
                        }
                    }
                }
            }
        }
    });
}
