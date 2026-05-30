# main.py
import urllib.parse
import xml.etree.ElementTree as ET
import requests
from pytrends.request import TrendReq

# 분리한 설정 가져오기
import config


def get_google_news_links(keyword, max_results=1):
    encoded_keyword = urllib.parse.quote(keyword)
    url = f"https://news.google.com/rss/search?q={encoded_keyword}&hl=ko&gl=KR&ceid=KR:ko"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        response = requests.get(url, headers=headers, timeout=10)
        root = ET.fromstring(response.content)
        return [{"title": item.find("title").text, "link": item.find("link").text} for item in
                root.findall(".//item")[:max_results]]
    except:
        return []


def get_trending_keywords():
    pytrends = TrendReq(hl='ko', tz=540)
    trends_data = {"국내": [], "해외(미국)": []}
    try:
        trends_data["국내"] = pytrends.trending_searches(pn='south_korea')[0].head(5).tolist()
    except:
        trends_data["국내"] = ["음식 트렌드", "신기술", "K-콘텐츠"]
    try:
        trends_data["해외(미국)"] = pytrends.trending_searches(pn='united_states')[0].head(5).tolist()
    except:
        pass
    return trends_data


def send_telegram_message(text):
    url = f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}/sendMessage"
    payload = {"chat_id": config.CHAT_ID, "text": text, "parse_mode": "Markdown"}
    requests.post(url, json=payload)


def main():
    trends = get_trending_keywords()
    message_lines = ["🔥 **오늘의 분야별 트렌드 & 뉴스 랭킹** 🔥\n"]

    for category, keywords in trends.items():
        if not keywords: continue
        message_lines.append(f"📍 __**{category} HOT 키워드**__")
        for idx, keyword in enumerate(keywords, 1):
            message_lines.append(f"\n{idx}위. **{keyword}**")
            news_items = get_google_news_links(keyword, max_results=1)
            if news_items:
                clean_title = news_items[0]['title'].split(" - ")[0]
                message_lines.append(f"🔗 [기사] {clean_title}\n{news_items[0]['link']}")
        message_lines.append("\n" + "=" * 30 + "\n")

    send_telegram_message("\n".join(message_lines))


if __name__ == "__main__":
    main()