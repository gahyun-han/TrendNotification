# main.py
import urllib.parse
import requests
import json
import config
import time  # 재시도 간격(sleep)을 위해 상단에 추가


# 1. 네이버 공식 API를 통해 안정적으로 뉴스 및 요약문 가져오기
def get_naver_news_api(keyword):
    """네이버 검색 API를 사용하여 키워드 관련 최신 뉴스 1개를 안전하게 가져옵니다."""
    encoded_keyword = urllib.parse.quote(keyword)
    url = f"https://openapi.naver.com/v1/search/news.json?query={encoded_keyword}&display=1&sort=sim"

    headers = {
        "X-Naver-Client-Id": config.NAVER_CLIENT_ID,
        "X-Naver-Client-Secret": config.NAVER_CLIENT_SECRET
    }

    try:
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code == 200:
            data = response.json()
            if data['items']:
                item = data['items'][0]
                # 태그 제거 (네이버 API 결과에 포함된 <b> 등 제거)
                title = item['title'].replace("<b>", "").replace("</b>", "").replace("&quot;", '"')
                description = item['description'].replace("<b>", "").replace("</b>", "").replace("&quot;", '"')

                return {
                    "title": title,
                    "link": item['originallink'] if item['originallink'] else item['link'],
                    "description": description  # AI에게 넘겨줄 기사 요약본
                }
        else:
            print(f"네이버 API 오류 코드: {response.status_code}")
    except Exception as e:
        print(f"네이버 API 요청 실패: {e}")
    return None


# 2. Gemini API 호출 (네이버가 준 description 기반 요약)
def get_ai_summary(keyword, text_snippet):
    if not text_snippet:
        return f"현재 '{keyword}' 관련 시장에서 새로운 움직임이 관측되어 대중의 이목을 끌고 있습니다."

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={config.GEMINI_API_KEY}"

    prompt = f"""
    당신은 트렌드 분석가입니다. 제공된 뉴스 개요를 바탕으로 '{keyword}'가 현재 왜 트렌드인지 설명 한 줄을 작성하세요.

    [작성 규칙]
    - 반드시 아래의 예시 포맷과 완전히 동일한 말투와 문장 구조로 작성하세요.
    - 예시: "MZ세대를 중심으로 ‘자극적인 조합’이나 ‘사진 찍기 좋은 메뉴’를 찾는 소비가 늘어나면서 외식 브랜드들의 메뉴 구성 방식에도 변화가 나타남. 맛뿐 아니라 보는 재미와 공유하고 싶은 요소를 자극함."
    - 추측성 발언(~인 것 같습니다)을 배제하고 명확한 어조(~함, ~임)로 끝내세요.
    - 절대 마크다운(예: **, *, `) 기호를 사용하지 마세요.

    [뉴스 개요]
    {text_snippet}
    """

    headers = {"Content-Type": "application/json"}
    payload = {"contents": [{"parts": [{"text": prompt}]}]}

    # 💡 타임아웃 에러 방지를 위한 2회 재시도 루프
    for attempt in range(2):
        try:
            # timeout을 10에서 30으로 대폭 늘림 (연결 5초, 읽기 30초)
            response = requests.post(url, headers=headers, json=payload, timeout=(5, 30))

            if response.status_code == 200:
                res_json = response.json()
                summary = res_json['candidates'][0]['content']['parts'][0]['text']
                return summary.strip()
            else:
                print(f"Gemini API 응답 오류 (시도 {attempt + 1}): {response.status_code}")

        except requests.exceptions.Timeout:
            print(f"⏰ Gemini 타임아웃 발생 (시도 {attempt + 1}/2) - 재시도합니다...")
            time.sleep(2)  # 2초 쉬고 다시 시도
        except Exception as e:
            print(f"Gemini API 일반 에러: {e}")
            break

    # 모든 시도가 실패했을 때 내보낼 안전 대진 문구
    return f"‘{keyword}’와 관련된 최신 흐름이 소셜 미디어와 검색어를 중심으로 빠르게 확산되며 주목받고 있음."

def get_trending_keywords():
    return ["두바이 초콜릿", "생과일 하이볼", "생성형 AI 검색"]


def send_telegram_message(text):
    url = f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}/sendMessage"

    # 마크다운 문법 충돌 위험을 원천 차단하기 위해 HTML 방식으로 안전하게 변경
    payload = {
        "chat_id": config.CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": False
    }
    try:
        response = requests.post(url, json=payload, timeout=10)
        if response.status_code == 200:
            print("🚀 텔레그램 메시지 발송 완료!")
        else:
            # 여기서 에러 코드가 잡히면 TOKEN이나 CHAT_ID 오타일 확률이 높습니다.
            print(f"❌ 텔레그램 전송 실패 (코드 {response.status_code}): {response.text}")
    except Exception as e:
        print(f"❌ 텔레그램 네트워크 에러: {e}")


def main():
    keywords = get_trending_keywords()
    message_lines = ["🔥 <b>오늘의 분야별 트렌드 맥락 리포트</b> 🔥\n"]

    for idx, keyword in enumerate(keywords, 1):
        print(f"[{idx}/{len(keywords)}] '{keyword}' 분석 중...")
        news_info = get_naver_news_api(keyword)

        if news_info:
            summary = get_ai_summary(keyword, news_info['description'])

            # HTML 태그 서식으로 안전하게 조립
            message_lines.append(f"{idx}위. <b>{keyword}</b>")
            message_lines.append(f"📝 <i>{keyword}</i> : {summary}")

            # 기사 제목 내 특수문자 부호 정제
            clean_title = news_info['title'].replace("<", "&lt;").replace(">", "&gt;")
            message_lines.append(f"🔗 <a href='{news_info['link']}'>[기사] {clean_title}</a>\n")
        else:
            message_lines.append(f"{idx}위. <b>{keyword}</b>\n🔗 관련 뉴스를 수집하지 못했습니다.\n")

    print("📤 텔레그램 메시지 발송 중...")
    send_telegram_message("\n".join(message_lines))


if __name__ == "__main__":
    main()