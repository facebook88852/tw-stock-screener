import json
import datetime
import urllib.request
import yfinance as yf
import pandas as pd

def fetch_twse_list():
    """從證交所 OpenAPI 取得上市股票清單與基本面（本益比、殖利率、淨值比）"""
    url = 'https://openapi.twse.com.tw/v1/exchangeReport/BWIBBU_ALL'
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode('utf-8'))

def main():
    print("開始抓取證交所清單...")
    bwibbu = fetch_twse_list()
    
    # 建立基本面字典
    info_map = {}
    tickers = []
    for item in bwibbu:
        code = item.get('Code', '').strip()
        if len(code) == 4 and code.isdigit():  # 篩選一般上市個股（排除權證等）
            info_map[code] = {
                'name': item.get('Name', ''),
                'pe': float(item['PEratio']) if item.get('PEratio') and item['PEratio'] != '' else None,
                'yield': float(item['DividendYield']) if item.get('DividendYield') and item['DividendYield'] != '' else 0.0,
                'pb': float(item['PBratio']) if item.get('PBratio') and item['PBratio'] != '' else None,
            }
            tickers.append(f"{code}.TW")

    print(f"共 {len(tickers)} 檔上市股票，開始透過 yfinance 下載近 1 年歷史日 K 計算均線...")
    # 批次下載近 1 年日 K（足夠算 5/20/60/120MA 與 240MA）
    data = yf.download(tickers, period="1y", group_by='ticker', threads=True, progress=False)

    results = []
    for ticker in tickers:
        code = ticker.replace('.TW', '')
        try:
            df = data[ticker].dropna(subset=['Close'])
            if len(df) < 20:
                continue
            close = df['Close']
            latest_close = float(close.iloc[-1])
            prev_close = float(close.iloc[-2]) if len(close) >= 2 else latest_close
            change = latest_close - prev_close
            change_pct = (change / prev_close * 100) if prev_close else 0
            volume_lots = int(float(df['Volume'].iloc[-1]) / 1000)

            ma5 = float(close.tail(5).mean()) if len(close) >= 5 else None
            ma20 = float(close.tail(20).mean()) if len(close) >= 20 else None
            ma60 = float(close.tail(60).mean()) if len(close) >= 60 else None
            ma120 = float(close.tail(120).mean()) if len(close) >= 120 else None

            info = info_map[code]
            results.append({
                'code': code,
                'name': info['name'],
                'close': round(latest_close, 2),
                'change': round(change, 2),
                'change_pct': round(change_pct, 2),
                'volume': volume_lots,
                'pe': info['pe'],
                'yield': info['yield'],
                'pb': info['pb'],
                'ma5': round(ma5, 2) if ma5 else None,
                'ma20': round(ma20, 2) if ma20 else None,
                'ma60': round(ma60, 2) if ma60 else None,
                'ma120': round(ma120, 2) if ma120 else None,
            })
        except Exception:
            continue

    output = {
        'updated_at': (datetime.datetime.utcnow() + datetime.timedelta(hours=8)).strftime('%Y-%m-%d %H:%M'),
        'count': len(results),
        'stocks': results
    }

    with open('stocks.json', 'w', encoding='utf-8') as f:
        json.dump(output, f, ensure_ascii=False)
    print(f"完成！已輸出 {len(results)} 檔股票至 stocks.json")

if __name__ == '__main__':
    main()
