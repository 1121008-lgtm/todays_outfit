import os
import random
import requests
from urllib.parse import quote
import streamlit as st

BASE_DIR = os.path.dirname(os.path.abspath(__file__))   # app.py가 있는 폴더 경로 (서버에서도 파일을 찾게)


# ============================================================
#  함수
# ============================================================

# 옷 데이터 파일을 읽어서 리스트로 만들기
def load_clothes(filename):
    clothes = []
    f = open(filename, "r", encoding="utf-8")
    f.readline()                          # 첫 줄(제목) 버리기

    for line in f:
        data = line.strip().split(",")
        item = {
            "name": data[0],              # 옷 이름 ex)블랙 롱패딩, 화이트 셔츠
            "type": data[1],              # 종류 ex)아우터, 상의, 하의, 신발, 아이템
            "min": int(data[2]),          # 최저 기온
            "max": int(data[3]),          # 최고 기온
            "tags": data[4].split("/"),   # 상황 태그 "면접/소개팅" → ["면접", "소개팅"]
            "gender": data[5],            # 성별: 여, 남, 공용
            "image": data[6],             # 사진명
        }
        clothes.append(item)              # 옷 정보가 담긴 딕셔너리를 리스트에 담기

    f.close()
    return clothes


# 기온 필터: 그 옷의 적정 기온 범위 안에 오늘 기온이 있는지
def temp_ok(item, temp):
    return item["min"] <= temp <= item["max"]


# 태그 필터 (OR 방식): 고른 상황 중 하나라도 그 옷의 태그에 있으면 OK
def tag_ok(item, situations):
    for s in situations:
        if s in item["tags"]:
            return True
    return False


# 성별 필터: 고른 성별이거나 공용이면 OK
def gender_ok(item, gender):
    return item["gender"] == gender or item["gender"] == "공용"


# 한 종류(ex. 상의)에서 세 가지 필터를 모두 통과한 후보 옷 목록
def get_candidates(clothes, kind, temp, situations, gender):
    candidates = []
    for item in clothes:
        if (item["type"] == kind
                and temp_ok(item, temp)
                and tag_ok(item, situations)
                and gender_ok(item, gender)):
            candidates.append(item)
    return candidates


# 종류별로 후보 중 하나씩 랜덤으로 골라서 코디 만들기
def recommend(clothes, temp, situations, gender):
    outfit = {}                                   # 결과: {종류: 옷}
    for kind in ["아우터", "상의", "하의", "신발", "아이템"]:
        candidates = get_candidates(clothes, kind, temp, situations, gender)
        if len(candidates) > 0:                   # 후보가 있을 때만 (더운 날은 아우터 없음)
            outfit[kind] = random.choice(candidates)
    return outfit


# 날씨 API 연동하기: 위도, 경도를 받아서 (현재 기온, 오늘 비 올 확률)을 돌려주기
def get_weather(lat, lon):
    response = requests.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m",                 # 지금 기온
            "daily": "precipitation_probability_max",    # 오늘 비 올 확률(%) 중 가장 높은 값
            "timezone": "Asia/Seoul",                    # '오늘'을 한국 시간 기준으로
            "forecast_days": 1,                          # 오늘 하루치만
        },
        timeout=5,                                       # 5초 안에 답이 없으면 포기
    )
    data = response.json()                               # JSON 글자를 딕셔너리로 바꾸기
    temp = data["current"]["temperature_2m"]             # "current" 안의 기온
    rain = data["daily"]["precipitation_probability_max"][0]   # "daily" 안의 리스트에서 오늘(0번)
    if rain is None:                                     # 값이 비어 있으면 0%로
        rain = 0
    return temp, rain


# 날씨에 따라 챙길 아이템 (비 → 우산, 너무 추우면 핫팩, 너무 더우면 휴대용 선풍기)
def weather_items(temp, rain):
    items = []
    if rain >= 50:
        items.append(("☔", "우산", f"오늘 비 올 확률 {rain}%! 우산 꼭 챙기세요"))
    elif rain >= 30:
        items.append(("🌂", "접이식 우산", f"비 올 확률 {rain}%. 가방에 작은 우산 하나 넣어두면 든든해요"))
    if temp <= 0:
        items.append(("🔥", "핫팩", "영하예요! 주머니에 핫팩 하나 쏙"))
    if temp >= 28:
        items.append(("🌀", "휴대용 선풍기", "너무 더워요! 휴대용 선풍기 필수"))
    return items


# 기온 숫자를 사람이 느끼는 말로 바꾸기
def feel_of(temp):
    if temp >= 23:
        return "더워요 🥵"
    elif temp >= 17:
        return "따뜻해요 🙂"
    elif temp >= 9:
        return "쌀쌀해요 🍂"
    else:
        return "추워요 🥶"


# 기온에 따라 배경에 깔 색 세 가지 (유리 뒤로 비치는 색)
def color_of(temp):
    if temp >= 23:
        return "#ffb199", "#ff9a9e", "#fecfef"      # 더울 때: 살구, 핑크
    elif temp >= 17:
        return "#a8edea", "#d4fc79", "#96e6a1"      # 따뜻할 때: 민트, 연두
    elif temp >= 9:
        return "#fddb92", "#f6d365", "#fda085"      # 쌀쌀할 때: 노랑, 주황
    else:
        return "#a1c4fd", "#c2e9fb", "#cfd9df"      # 추울 때: 하늘, 얼음색


# 무신사 검색 링크 만들기 (옷 이름을 주소에 넣을 수 있게 quote로 변환)
def musinsa_link(name):
    return "https://www.musinsa.com/search/goods?keyword=" + quote(name)


# 상황별 코멘트 한 줄 
def pick_comment(situations):
    comments = {
        "오피스": [
            "면접이나 출근룩으로 입을 수 있는 스타일이에요.💼",
        ],
        "데이트": [
            "데이트하기 딱 좋은 옷이에요.🥰",
            "데이트 성공률이 올라가는 옷이에요."
        ],
        "일상": [
            "시험기간이나 학교갈 때 입기 좋은 옷이에요.🙂",
            "꾸안꾸의 정석"
        ],
        "스포츠": [
            "이 옷은 운동 효율을 올려줍니다.😎",
            "운동할 때 입기 딱 좋은 옷이에요."
        ],
    }
    s = random.choice(situations)                 # 고른 상황 중 하나
    return random.choice(comments[s])             # 그 상황 멘트 중 하나


# 결과 화면 맨 위 큰 카드 (HTML/CSS로 꾸미기, 유리 카드 + 큰 숫자)
def show_header(place, temp, situations, comment):
    st.markdown(
        f"""
        <div class="hero glass">
            <div class="hero-place">{place}</div>
            <div class="hero-temp">{temp}°</div>
            <div class="hero-feel">{feel_of(temp)}</div>
            <div class="hero-look">오늘은 <b>{' · '.join(situations)}</b> 룩</div>
            <div class="hero-comment">{comment}</div>
        </div>
        """,
        unsafe_allow_html=True,                   # HTML을 그대로 그리라는 뜻
    )


# 화면 전체 디자인 (CSS): Liquid Glass 느낌
#  - 뒤에 은은한 색 배경을 깔고
#  - 그 위 카드/버튼을 반투명 유리처럼 (backdrop-filter: blur = 뒤를 흐리게 비춤)
#  bg1, bg2, bg3 = 배경에 깔 색 세 가지 (결과 화면에서는 기온에 따라 바뀜)
def apply_style(bg1="#a1c4fd", bg2="#fbc2eb", bg3="#c2e9fb"):
    st.markdown(
        f"""
        <style>
        /* 애플 느낌 한글 글꼴 Pretendard (인터넷 안 되면 시스템 글꼴로) */
        @import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.css');
        html, body, [class*="css"], .stApp, button, input, textarea {{
            font-family: 'Pretendard', -apple-system, BlinkMacSystemFont,
                         'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif !important;
        }}

        /* 배경: 색 세 개를 동그랗게 번지게 겹친 그라데이션 (유리 뒤로 비칠 색) */
        .stApp {{
            background:
                radial-gradient(circle at 15% 20%, {bg1} 0%, transparent 45%),
                radial-gradient(circle at 85% 30%, {bg2} 0%, transparent 45%),
                radial-gradient(circle at 50% 90%, {bg3} 0%, transparent 50%),
                #eef1f7;
            background-attachment: fixed;
        }}
        [data-testid="stHeader"] {{ background: transparent; }}

        /* 가운데 정렬 + 넉넉한 여백 */
        .block-container {{ max-width: 720px; padding-top: 3rem; padding-bottom: 4rem; }}

        /* 제목 */
        h1 {{ font-weight: 700 !important; letter-spacing: -0.03em; color: #1d1d1f; }}
        h3 {{ font-weight: 600 !important; letter-spacing: -0.02em; color: #1d1d1f; }}

        /* ---- 유리 효과 공통 ----
           반투명 흰색 + 뒤 흐리게 + 밝은 테두리 + 위쪽 하이라이트 + 부드러운 그림자 */
        .glass, [class*="st-key-card"], [data-testid="stAlert"] {{
            background: rgba(255, 255, 255, 0.35) !important;
            backdrop-filter: blur(24px) saturate(180%);
            -webkit-backdrop-filter: blur(24px) saturate(180%);
            border: 1px solid rgba(255, 255, 255, 0.6) !important;
            box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.8),
                        0 8px 32px rgba(31, 38, 135, 0.12);
        }}
        [class*="st-key-card"] {{ border-radius: 28px !important; padding: 20px !important; }}
        [data-testid="stAlert"] {{ border-radius: 18px !important; }}
        [data-testid="stAlert"] > div {{ background: transparent !important; }}

        /* 선택 상자, 입력칸도 유리처럼 */
        [data-baseweb="select"] > div, [data-baseweb="input"] > div,
        [data-testid="stSelectbox"] [role="group"], [data-testid="stMultiSelect"] [role="group"] {{
            background: rgba(255, 255, 255, 0.45) !important;
            backdrop-filter: blur(16px);
            border: 1px solid rgba(255, 255, 255, 0.7) !important;
            border-radius: 14px !important;
        }}

        /* 버튼: 유리 알약 모양 */
        .stButton > button, .stLinkButton > a {{
            border-radius: 980px !important;
            font-weight: 500;
            background: rgba(255, 255, 255, 0.45) !important;
            backdrop-filter: blur(16px);
            border: 1px solid rgba(255, 255, 255, 0.8) !important;
            box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.9), 0 4px 14px rgba(0, 0, 0, 0.06);
            color: #1d1d1f !important;
            transition: all 0.2s ease;
        }}
        .stButton > button[kind="primary"],
        [data-testid="stBaseButton-primary"] {{
            background: rgba(0, 113, 227, 0.85) !important;
            border: 1px solid rgba(255, 255, 255, 0.5) !important;
            color: white !important;
        }}
        .stButton > button:hover, .stLinkButton > a:hover {{ transform: scale(1.02); }}

        /* 결과 화면 헤더 카드 */
        .hero {{ border-radius: 32px; padding: 40px 24px; text-align: center; margin-bottom: 28px; }}
        .hero-place   {{ font-size: 15px; color: #3a3a3c; }}
        .hero-temp    {{ font-size: 96px; font-weight: 700; letter-spacing: -0.04em; line-height: 1.1;
                         color: #1d1d1f; }}
        .hero-feel    {{ font-size: 20px; color: #1d1d1f; font-weight: 500; }}
        .hero-look    {{ font-size: 17px; color: #1d1d1f; margin-top: 18px; }}
        .hero-comment {{ font-size: 15px; color: #3a3a3c; margin-top: 8px; }}

        /* 사진 모서리도 둥글게 */
        [data-testid="stImage"] img {{ border-radius: 20px; }}

        /* Streamlit 기본 메뉴, 아래 글씨 숨기기 */
        #MainMenu, footer {{ visibility: hidden; }}
        </style>
        """,
        unsafe_allow_html=True,
    )


# 로고 (해 + 옷걸이 심볼을 유리 타일에 담고, 옆에 "오늘의 옷" 글자)
#  big=True면 입력 화면용 큰 로고, False면 결과 화면 위 작은 로고
def show_logo(big=True):
    tile = 76 if big else 44                       # 유리 타일 크기(px)
    icon = 56 if big else 32                       # 심볼 크기(px)
    word = 44 if big else 24                       # 글자 크기(px)
    st.markdown(
        f"""
        <div style="display:flex; align-items:center; gap:{14 if big else 10}px; margin:{'4px 0 18px' if big else '0 0 6px'};">
            <div class="glass" style="width:{tile}px; height:{tile}px; border-radius:{tile * 0.27}px;
                        display:flex; align-items:center; justify-content:center;">
                <svg viewBox="0 0 120 120" width="{icon}" height="{icon}" role="img" aria-label="오늘의 옷 로고">
                    <circle cx="88" cy="34" r="15" fill="#FFB547"></circle>
                    <path d="M51 31 a9 9 0 1 1 9 9 v7" fill="none" stroke="#1d1d1f" stroke-width="7"
                          stroke-linecap="round" stroke-linejoin="round"></path>
                    <path d="M60 47 L18 81 a5 5 0 0 0 3 9 H99 a5 5 0 0 0 3 -9 Z" fill="none" stroke="#1d1d1f"
                          stroke-width="7" stroke-linecap="round" stroke-linejoin="round"></path>
                </svg>
            </div>
            <div>
                <div style="font-size:{word}px; font-weight:800; letter-spacing:-0.04em; line-height:1.1; color:#1d1d1f;">오늘의 옷</div>
                <div style="font-size:{12 if big else 10}px; letter-spacing:0.3em; color:#3a3a3c; margin-top:4px;">TODAY'S OUTFIT</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# 옷 하나를 큰 카드로 보여주기 (왼쪽: 큰 사진 / 오른쪽: 종류, 이름, 버튼)
# 카드 오른쪽 칸(info)을 돌려줘서, 거기에 "다른 옷" 버튼을 붙일 수 있게
def show_card(kind, item):
    card = st.container(border=True, key="card_" + kind)   # 상자 하나 = 옷 하나 (key는 CSS로 꾸밀 때 이름표)
    pic, info = card.columns([3, 2])              # 사진 칸을 더 넓게 (3:2)

    image_path = os.path.join(BASE_DIR, "images", item["image"])
    if os.path.exists(image_path):                # 이미지 파일이 있으면 사진
        pic.image(image_path, use_container_width=True)
    else:                                         # 없으면 회색 상자
        pic.markdown(
            "<div style='height:260px; background:rgba(255,255,255,0.35); border-radius:20px; "
            "display:flex; align-items:center; justify-content:center; color:#86868b;'>"
            "이미지 준비 중</div>",
            unsafe_allow_html=True,
        )

    info.caption(kind)
    info.markdown(f"### {item['name']}")
    info.link_button("무신사에서 보기", musinsa_link(item["name"]), use_container_width=True)
    return info


# ============================================================
#  데이터
# ============================================================

# 서울: 구 이름: (위도, 경도)
seoul_gu = {
    "강남구": (37.52, 127.05),
    "강서구": (37.55, 126.85),
    "관악구": (37.48, 126.95),
    "광진구": (37.54, 127.08),
    "노원구": (37.65, 127.06),
    "마포구": (37.57, 126.90),
    "서초구": (37.48, 127.03),
    "성동구": (37.56, 127.04),
    "송파구": (37.52, 127.11),
    "영등포구": (37.53, 126.90),
    "용산구": (37.53, 126.99),
    "종로구": (37.57, 126.98),
    "중구": (37.56, 127.00),
}

# 다른 지역: 지역 이름: (대표 도시, 위도, 경도)
regions = {
    "경기도": ("수원", 37.26, 127.03),
    "강원도": ("강릉", 37.75, 128.88),
    "충청도": ("대전", 36.35, 127.38),
    "전라도": ("광주", 35.16, 126.85),
    "경상도": ("부산", 35.18, 129.08),
    "제주도": ("제주", 33.50, 126.53),
}

clothes = load_clothes(os.path.join(BASE_DIR, "clothes.txt"))


# ============================================================
#  화면
#  st.session_state = 다시 실행돼도 지워지지 않는 보관함(딕셔너리)
#  "page" 값을 보고 입력 화면 / 결과 화면 중 하나를 그린다
# ============================================================

st.set_page_config(page_title="오늘의 옷", page_icon="👕")
apply_style()                                     # 화면 전체 디자인 입히기

# 처음 접속했을 때 현재 화면을 "input"으로
if "page" not in st.session_state:
    st.session_state.page = "input"


# ---------------- 입력 화면 ----------------
if st.session_state.page == "input":
    show_logo(big=True)                           # 글자 제목 대신 로고
    st.write("날씨와 일정에 맞는 옷을 추천해드려요.")

    # 1. 지역을 고르면 그 지역의 현재 기온 가져오기
    st.write("현재 지역을 골라주세요.")
    region = st.selectbox("지역", ["서울"] + list(regions.keys()))

    if region == "서울":
        gu = st.selectbox("구", list(seoul_gu.keys()))
        lat, lon = seoul_gu[gu]                   # 고른 구 이름을 키로 좌표 꺼내기
        place = "서울 " + gu
    else:
        city_name, lat, lon = regions[region]     # 튜플을 대표 도시, 위도, 경도로 나눠 받기
        place = f"{region}({city_name})"
        st.caption("세부 지역은 서비스 준비 중이에요")

    # 날씨 API가 실패해도(와이파이 문제 등) 프로그램이 멈추지 않게
    try:
        temp, rain = get_weather(lat, lon)
        temp = round(temp)
        st.write(f"**{place}** 현재 기온 : **{temp}도** · {feel_of(temp)} · 비 올 확률 **{rain}%**")
    except Exception:
        st.warning("날씨를 불러오지 못했어요. 기온을 직접 골라주세요.")
        temp = st.slider("오늘 기온 (°C)", -15, 35, 10)
        rain = 0

    # 발표 시연용: 맑은 날에도 비 오는 날 화면을 보여줄 수 있게
    if st.checkbox("☔ 비 오는 날로 가정하기 (시연용)"):
        rain = 100


    # 2. 오늘 일정(상황) 고르기 - 여러 개 고를 수 있음
    situations = st.multiselect("오늘 일정", ["오피스", "데이트", "일상", "스포츠"], default=["일상"])

    # 3. 성별 고르기
    gender = st.radio("성별", ["여", "남"], horizontal=True)

    # 4. 버튼을 누르면 결과를 보관함에 저장하고 결과 화면으로 이동
    if st.button("코디 추천받기", type="primary", use_container_width=True):
        if len(situations) == 0:
            st.warning("일정을 하나 이상 골라주세요!")
        else:
            st.session_state.outfit = recommend(clothes, temp, situations, gender)
            st.session_state.temp = temp
            st.session_state.rain = rain
            st.session_state.place = place
            st.session_state.situations = situations
            st.session_state.gender = gender
            st.session_state.comment = pick_comment(situations)
            st.session_state.effect_done = False  # 눈/풍선 효과는 처음 한 번만
            st.session_state.page = "result"
            st.rerun()                            # 화면을 바로 다시 그리기


# ---------------- 결과 화면 ----------------
else:
    # 보관함에서 꺼내기
    outfit = st.session_state.outfit
    temp = st.session_state.temp
    rain = st.session_state.rain
    place = st.session_state.place
    situations = st.session_state.situations
    gender = st.session_state.gender

    bg1, bg2, bg3 = color_of(temp)               # 결과 화면은 기온에 맞는 배경색으로
    apply_style(bg1, bg2, bg3)

    # 날씨 연출: 추우면 눈, 아니면 풍선 (바꾸기 버튼 눌렀을 땐 다시 안 나오게)
    if not st.session_state.effect_done:
        if temp < 9:
            st.snow()
        else:
            st.balloons()
        st.session_state.effect_done = True

    show_logo(big=False)                          # 위에 작은 로고
    st.title("오늘의 추천 코디")
    show_header(place, temp, situations, st.session_state.comment)

    # 날씨 아이템 안내 (비, 추위, 더위)
    for emoji, name, message in weather_items(temp, rain):
        box, btn = st.columns([4, 1])
        box.info(f"{emoji} {message}")
        btn.link_button(f"{name} 보기", musinsa_link(name), use_container_width=True)

    # 옷을 하나씩 세로로 큰 카드에 보여주기
    for kind, item in outfit.items():
        info = show_card(kind, item)

        # 다른 옷으로 바꾸기: 같은 조건의 후보 중 지금 옷이 아닌 것으로 교체
        if info.button("다른 옷 보기", key="swap_" + kind, use_container_width=True):
            candidates = get_candidates(clothes, kind, temp, situations, gender)
            others = []
            for c in candidates:
                if c["name"] != item["name"]:
                    others.append(c)
            if len(others) > 0:
                st.session_state.outfit[kind] = random.choice(others)
                st.rerun()
            else:
                info.caption("바꿀 옷이 없어요 😅")

    st.divider()
    if st.button("다시 고르기", use_container_width=True):
        st.session_state.page = "input"
        st.rerun()
