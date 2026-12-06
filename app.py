import html
import re
from collections import defaultdict

import streamlit as st

from api import (
    get_all_qualifications,
    get_technical_exam_information,
    clear_api_cache,
    get_api_key,
)


# =========================================================
# 1. 페이지 설정 및 디자인
# =========================================================
st.set_page_config(
    page_title="PNU 자격증 나침반",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;600;700;800;900&display=swap');
    html, body, [class*="css"] { font-family: 'Noto Sans KR', sans-serif; }
    .stApp { background: #F5F7FA; }
    [data-testid="stHeader"] { background: rgba(245,247,250,.92); }
    .block-container { max-width: 1160px; padding-top: 2rem; padding-bottom: 4rem; }
    .hero {
        background: linear-gradient(118deg,#142B49 0%,#1D4965 65%,#287E7B 100%);
        border-radius: 24px; padding: 38px 42px; color: white;
        margin-bottom: 28px; box-shadow: 0 14px 32px rgba(20,43,73,.12);
    }
    .hero-kicker { color:#B8E7DF; font-size:12px; font-weight:800; letter-spacing:1.8px; margin-bottom:12px; }
    .hero-title { color:#fff; font-size:32px; line-height:1.42; font-weight:900; margin:0 0 10px; }
    .hero-desc { color:#E0EAF0; font-size:14px; line-height:1.85; margin:0; }
    .section-title { color:#172B43; font-size:22px; font-weight:850; margin:8px 0 4px; }
    .section-desc { color:#788697; font-size:13px; margin-bottom:16px; }
    .result-card {
        background:#fff; border:1px solid #E5EBF1; border-radius:18px;
        padding:22px 24px; margin:12px 0 8px; box-shadow:0 5px 18px rgba(25,45,70,.035);
    }
    .result-kicker { color:#168078; font-size:11px; font-weight:800; letter-spacing:1px; margin-bottom:7px; }
    .result-name { color:#172B43; font-size:21px; font-weight:850; line-height:1.45; }
    .result-meta { color:#7B8795; font-size:12px; margin-top:8px; }
    .reason-heading { color:#28465B; font-size:13px; font-weight:800; margin:15px 0 7px; }
    .reason { color:#536273; font-size:13px; line-height:1.85; margin:3px 0; }
    .tag { display:inline-block; background:#EEF5F5; color:#28736F; padding:5px 9px; border-radius:20px; font-size:11px; margin:7px 4px 0 0; }
    .footer { color:#8A96A3; font-size:11px; line-height:1.8; border-top:1px solid #E4EAF0; padding-top:18px; margin-top:42px; }
    div.stButton > button[kind="primary"] {
        background:#16766F; border:1px solid #16766F; color:white;
        border-radius:11px; min-height:48px; font-weight:800;
    }
    div.stButton > button[kind="primary"]:hover { background:#105F5A; border-color:#105F5A; }
    div[data-testid="stSelectbox"] label { color:#34495E; font-weight:750; }
    div[data-testid="stExpander"] { background:white; border:1px solid #E7EDF2; border-radius:12px; }
    @media(max-width:700px) {
        .hero { padding:27px 22px; }
        .hero-title { font-size:25px; }
        .result-card { padding:18px; }
        .result-name { font-size:18px; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# =========================================================
# 2. 부산대학교 단과대학·학과 목록
# =========================================================
PNU_MAJORS = {
    "인문대학": [
        "국어국문학과", "중어중문학과", "일어일문학과", "영어영문학과",
        "불어불문학과", "독어독문학과", "노어노문학과", "한문학과",
        "언어정보학과", "사학과", "철학과", "고고학과",
    ],
    "사회과학대학": [
        "행정학과", "정치외교학과", "사회복지학과", "사회학과",
        "심리학과", "문헌정보학과", "미디어커뮤니케이션학과",
    ],
    "자연과학대학": [
        "수학과", "통계학과", "물리학과", "화학과", "생명과학과",
        "미생물학과", "분자생물학과", "지질환경과학과",
        "대기환경과학과", "해양학과",
    ],
    "공과대학": [
        "기계공학부", "고분자공학과", "유기소재시스템공학과",
        "화공생명공학과", "환경공학과", "전기공학전공",
        "전자공학전공", "반도체공학전공", "조선해양공학과",
        "재료공학부", "산업공학과", "항공우주공학과",
        "건축공학과", "건축학과", "도시공학과",
        "사회기반시스템공학과", "미래도시건축환경융합전공",
        "첨단IT자율전공", "첨단모빌리티자율전공",
        "첨단소재자율전공", "스마트시티전공", "X-모빌리티융합학부",
        "스마트가전공학과",
    ],
    "사범대학": [
        "국어교육과", "영어교육과", "독어교육과", "불어교육과",
        "교육학과", "유아교육과", "특수교육과", "일반사회교육과",
        "역사교육과", "지리교육과", "윤리교육과", "수학교육과",
        "물리교육과", "화학교육과", "생물교육과",
        "지구과학교육과", "체육교육과",
    ],
    "경제통상대학": [
        "무역학부", "경제학부", "관광컨벤션학과", "국제학부",
        "공공정책학부",
    ],
    "경영대학": ["경영학과"],
    "약학대학": ["약학전공", "제약학전공"],
    "생활과학대학": [
        "아동가족학과", "의류학과", "식품영양학과",
        "실내환경디자인학과", "스포츠과학과",
    ],
    "예술대학": [
        "음악학과", "한국음악학과", "미술학과", "조형학과",
        "디자인학과", "무용학과", "예술문화영상학과",
    ],
    "나노과학기술대학": [
        "나노메카트로닉스공학과", "나노에너지공학과",
        "광메카트로닉스공학과",
    ],
    "생명자원과학대학": [
        "식물생명과학과", "원예생명과학과", "동물생명자원과학과",
        "식품공학과", "생명환경화학과", "바이오소재과학과",
        "바이오산업기계공학과", "조경학과", "식품자원경제학과",
        "IT응용공학과", "바이오환경에너지학과",
    ],
    "간호대학": ["간호학과"],
    "의과대학": ["의예과", "의학과"],
    "정보의생명공학대학": [
        "정보컴퓨터공학부", "컴퓨터공학전공", "인공지능전공",
        "디자인테크놀로지전공", "의생명융합공학부",
    ],
    "학부대학": [
        "자유전공학부", "첨단융합학부", "미래에너지전공",
        "나노소자첨단제조전공", "광메카트로닉스공학전공",
        "AI융합계산과학전공", "응용생명융합학부",
        "그린바이오과학전공", "생명자원시스템공학전공",
        "글로벌자유전공학부",
    ],
}


# =========================================================
# 3. 전공 계열 및 추천 키워드
# =========================================================
MAJOR_GROUPS = {
    "기계": ["기계", "모빌리티", "항공", "조선", "메카트로닉스", "가전"],
    "전기전자": ["전기", "전자", "반도체", "에너지", "소자"],
    "컴퓨터": ["컴퓨터", "인공지능", "AI", "정보", "디지털", "테크놀로지"],
    "산업공학": ["산업공학"],
    "화공재료": ["화공", "화학", "고분자", "소재", "환경", "재료"],
    "건설건축": ["건축", "도시", "토목", "사회기반", "시티", "조경"],
    "경영경제": ["경영", "경제", "무역", "국제", "관광", "통상", "식품자원경제"],
    "인문사회": ["행정", "정치", "사회", "심리", "문헌", "미디어", "국어", "중어",
               "일어", "영어", "불어", "독어", "노어", "한문", "언어", "사학",
               "철학", "고고", "자유전공", "글로벌"],
    "자연과학": ["수학", "통계", "물리", "화학", "과학", "해양", "지질", "대기"],
    "농생명": ["생명", "바이오", "식품", "농업", "원예", "식물", "동물", "IT응용"],
    "예체능": ["음악", "미술", "조형", "디자인", "무용", "체육", "스포츠", "의류", "아동"],
    "교육": ["교육", "교원", "청소년", "상담"],
    "의료": ["약학", "제약", "간호", "의학", "의예", "의생명"],
}

GROUP_KEYWORDS = {
    "기계": ["기계", "자동차", "모빌리티", "설비", "냉동", "공조", "용접", "에너지", "생산", "정비", "건설기계", "금형"],
    "전기전자": ["전기", "전자", "전력", "반도체", "정보통신", "통신", "전기공사", "소방"],
    "컴퓨터": ["정보처리", "정보보안", "정보통신", "전자계산", "네트워크", "데이터", "컴퓨터", "소프트웨어"],
    "산업공학": ["산업안전", "품질", "물류", "생산", "인간공학", "경영", "유통", "안전"],
    "화공재료": ["화공", "화학", "위험물", "가스", "에너지", "환경", "재료", "금속", "도금", "품질"],
    "건설건축": ["건축", "토목", "측량", "건설", "도시", "조경", "지적", "철도", "콘크리트"],
    "경영경제": ["경영", "경제", "회계", "세무", "무역", "물류", "유통", "노무", "감정평가", "중개", "관세"],
    "인문사회": ["사회복지", "상담", "청소년", "행정", "노무", "법률", "교육", "관광", "통역"],
    "자연과학": ["화학", "생물", "환경", "기상", "수질", "대기", "생명", "식품", "분석"],
    "농생명": ["농업", "농산물", "식품", "축산", "수산", "종자", "유기농업", "품질"],
    "예체능": ["디자인", "문화", "스포츠", "체육", "조경", "의류"],
    "교육": ["교육", "교원", "청소년", "상담", "한국어"],
    "의료": ["간호", "의료", "보건", "위생", "임상", "약사", "의약", "생명", "안전"],
}

PROFESSIONAL_KEYWORDS = {
    "경영경제": {
        "공인노무사": ["노무", "인사", "노동"], "가맹거래사": ["가맹", "유통", "경영"],
        "공인중개사": ["부동산", "중개"], "세무사": ["세무", "회계", "세금"],
        "관세사": ["관세", "무역"], "경영지도사": ["경영", "기업"],
        "기술지도사": ["기업", "기술"], "감정평가사": ["감정평가", "부동산"],
        "물류관리사": ["물류", "유통"],
    },
    "인문사회": {
        "사회복지사": ["사회복지", "복지"], "청소년지도사": ["청소년", "교육"],
        "청소년상담사": ["청소년", "상담"], "행정사": ["행정", "민원"],
        "관광통역안내사": ["관광", "통역"],
    },
    "건설건축": {
        "주택관리사": ["주택", "시설", "관리"],
        "국가유산수리기술자": ["건축", "문화유산"],
        "국가유산수리기능자": ["건축", "문화유산"],
    },
    "농생명": {
        "농산물품질관리사": ["농산물", "품질"],
        "수산물품질관리사": ["수산물", "품질"],
        "손해평가사": ["농업", "손해평가"],
    },
    "기계": {"소방시설관리사": ["설비", "소방", "시설"]},
}


# =========================================================
# 4. 데이터 정규화 및 자격 종류 판별
# =========================================================
def value_of(item, *keys):
    for key in keys:
        value = item.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def qualification_name(item):
    return value_of(item, "jmfldnm", "qualname", "jmNm", "name")


def qualification_code(item):
    return value_of(item, "jmcd", "jmfldcd", "jmCd")


def qualification_category(item):
    return value_of(item, "qualgbnm", "qualgbcd", "qualType")


def qualification_series(item):
    return value_of(item, "seriesnm", "seriesName")


def qualification_job(item):
    return value_of(item, "obligfldnm", "obligFldNm")


def qualification_middle_job(item):
    return value_of(item, "mdobligfldnm", "mdObligFldNm")


PROFESSIONAL_NAMES = (
    "공인노무사", "가맹거래사", "공인중개사", "세무사", "관세사",
    "행정사", "소방안전교육사", "소방시설관리사", "관광통역안내사",
    "호텔관리사", "호텔경영사", "호텔서비스사", "국가유산수리기술자",
    "국가유산수리기능자", "농산물품질관리사", "경매사", "경영지도사",
    "기술지도사", "변리사", "사회복지사", "정수시설운영관리사",
    "산업안전지도사", "산업보건지도사", "주택관리사", "감정평가사",
    "물류관리사", "검수사", "검량사", "감정사", "청소년지도사",
    "청소년상담사", "수산물품질관리사", "손해평가사",
)


def classify_qualification(item):
    category = re.sub(r"\s+", "", qualification_category(item))
    name = qualification_name(item)
    series = qualification_series(item)

    if "국가전문자격" in category:
        return "국가전문자격"
    if "국가기술자격" in category:
        return "국가기술자격"

    # 분류명이 비어 있거나 코드만 온 경우에 한해 이름/등급으로 보완한다.
    if any(word in name for word in PROFESSIONAL_NAMES):
        return "국가전문자격"
    if any(word in (name + " " + series) for word in ("기술사", "기능장", "산업기사", "기사", "기능사")):
        return "국가기술자격"
    return "분류 확인 필요"


def major_group(major):
    for group, words in MAJOR_GROUPS.items():
        if any(word in major for word in words):
            return group
    return "인문사회"


# =========================================================
# 5. 추천 알고리즘
# =========================================================
# 추천 기준:
# - 자격증 이름 또는 공식 직무 분야에서 전공 연관성이 직접 확인되어야 한다.
# - 단순히 중직무 분야의 넓은 키워드만 겹치는 자격증은 추천하지 않는다.
# - 점수 기준을 통과한 자격증 중 상위 5개까지만 보여준다.
RECOMMENDATION_MIN_SCORE = 6


def score_certificate(item, major):
    group = major_group(major)
    name = qualification_name(item)
    job = qualification_job(item)
    middle = qualification_middle_job(item)

    score = 0
    matched = []
    has_direct_match = False

    for keyword in GROUP_KEYWORDS.get(group, []):
        if keyword in name:
            score += 6
            matched.append(keyword)
            has_direct_match = True
        elif keyword in job:
            score += 6
            matched.append(keyword)
            has_direct_match = True
        elif keyword in middle:
            # 중직무 분야는 범위가 넓을 수 있어 낮은 점수만 부여한다.
            score += 2
            matched.append(keyword)

    # 국가전문자격은 전공 계열별로 명시한 연관 자격만 별도 가점한다.
    for professional_name, related_words in PROFESSIONAL_KEYWORDS.get(group, {}).items():
        if professional_name in name:
            score += 8
            matched.extend(related_words)
            has_direct_match = True

    return score, list(dict.fromkeys(matched)), has_direct_match


def recommendation_reasons(item, major, matched):
    name = qualification_name(item)
    job = qualification_job(item)
    middle = qualification_middle_job(item)
    group = major_group(major)

    reasons = [
        f"{major}의 전공 계열({group})과 자격 종목의 공식 정보를 비교해 선정했습니다.",
    ]

    if job:
        reasons.append(f"Q-Net에 등록된 직무 분야는 '{job}'입니다.")
    elif middle:
        reasons.append(f"Q-Net에 등록된 중직무 분야는 '{middle}'입니다.")
    else:
        reasons.append("Q-Net 직무 분야 정보가 없어 자격증 종목명 중심으로 연관성을 판단했습니다.")

    if matched:
        reasons.append("전공과 직접 연결되는 키워드가 확인되었습니다: " + ", ".join(matched[:4]) + ".")
    reasons.append("추천은 전공 키워드와 공개된 종목 정보를 바탕으로 한 참고 결과입니다.")
    reasons.append(f"{name}의 실제 업무, 응시 자격 및 시험 과목을 공식 안내에서 확인한 뒤 준비 여부를 결정하세요.")
    return reasons


def recommend_certificates(data, major, selected_type):
    results = []
    seen = set()

    for item in data:
        if classify_qualification(item) != selected_type:
            continue

        name = qualification_name(item)
        code = qualification_code(item)
        if not name:
            continue

        # 같은 자격증이 API 응답에 중복으로 포함된 경우 한 번만 평가한다.
        unique_key = code or name
        if unique_key in seen:
            continue
        seen.add(unique_key)

        score, matched, has_direct_match = score_certificate(item, major)

        # 직접적인 전공 연관성이 없거나 최소 점수에 미달하면 제외한다.
        if not has_direct_match or score < RECOMMENDATION_MIN_SCORE:
            continue

        results.append({
            "item": item,
            "score": score,
            "matched": matched,
            "reasons": recommendation_reasons(item, major, matched),
        })

    results.sort(key=lambda row: (-row["score"], qualification_name(row["item"])))

    # 관련성 기준을 통과한 결과만 최대 5개 표시한다. 5개를 채우려고 추가하지 않는다.
    return results[:5]


# =========================================================
# 6. 시험일정 데이터 표시
# =========================================================
def format_date(value):
    digits = re.sub(r"\D", "", str(value or ""))
    if len(digits) == 8:
        return f"{digits[:4]}.{digits[4:6]}.{digits[6:8]}"
    return ""


def exam_value(item, *keys):
    return value_of(item, *keys)


def render_exam_schedule(item):
    code = qualification_code(item)
    if not code:
        st.info("종목 코드가 없어 시험정보를 조회할 수 없습니다.")
        return

    try:
        with st.spinner("Q-Net 시험정보를 조회하고 있습니다..."):
            exams = get_technical_exam_information(code)
    except Exception as exc:
        st.error(f"시험정보 조회에 실패했습니다: {exc}")
        return

    if not exams:
        st.info("Q-Net에서 현재 제공하는 시험정보가 없습니다.")
        return

    shown = 0
    for exam in exams:
        title = exam_value(exam, "implplannm", "implPlanNm") or "시험 일정"
        round_no = exam_value(exam, "implseq", "implSeq")
        if round_no:
            title += f" · {round_no}회차"

        schedule_fields = [
            ("필기 원서접수", ("docregstartdt", "docRegStartDt"), ("docregenddt", "docRegEndDt")),
            ("필기 시험", ("docexamstartdt", "docExamStartDt"), ("docexamenddt", "docExamEndDt")),
            ("실기 원서접수", ("pracregstartdt", "pracRegStartDt"), ("pracregenddt", "pracRegEndDt")),
            ("실기 시험", ("pracexamstartdt", "pracExamStartDt"), ("pracexamenddt", "pracExamEndDt")),
        ]

        rows = []
        for label, start_keys, end_keys in schedule_fields:
            start = format_date(exam_value(exam, *start_keys))
            end = format_date(exam_value(exam, *end_keys))
            if start or end:
                rows.append((label, f"{start or '미정'} ~ {end or '미정'}"))

        written_pass = format_date(exam_value(exam, "docpassdt", "docPassDt"))
        practical_pass = format_date(exam_value(exam, "pracpassdt", "pracPassDt"))

        if not rows and not written_pass and not practical_pass:
            continue

        shown += 1
        st.markdown(f"**{html.escape(title)}**")
        for label, value in rows:
            st.write(f"- {label}: {value}")
        if written_pass:
            st.write(f"- 필기 합격 발표: {written_pass}")
        if practical_pass:
            st.write(f"- 최종 합격 발표: {practical_pass}")
        st.divider()

    if shown == 0:
        st.info("응답은 받았지만 표시할 수 있는 날짜 항목이 없습니다.")


# =========================================================
# 7. 세션 상태 및 학과 선택 이벤트
# =========================================================
def on_college_change():
    college = st.session_state.get("college_select", "")
    majors = PNU_MAJORS.get(college, [])
    st.session_state["major_select"] = majors[0] if majors else ""
    st.session_state["recommendations"] = None
    st.session_state["result_context"] = None


if "recommendations" not in st.session_state:
    st.session_state["recommendations"] = None
if "result_context" not in st.session_state:
    st.session_state["result_context"] = None
if "favorites" not in st.session_state:
    st.session_state["favorites"] = []


# =========================================================
# 8. 사이드바
# =========================================================
with st.sidebar:
    st.markdown("## 🎓 PNU Compass")
    st.caption("부산대학교 국가자격증 추천 서비스")
    st.divider()
    st.markdown("### 관심 자격증")
    if st.session_state["favorites"]:
        for favorite in st.session_state["favorites"]:
            st.write(f"☆ {favorite}")
    else:
        st.caption("아직 저장한 자격증이 없습니다.")
    st.divider()
    if st.button("자격증 데이터 새로고침", use_container_width=True):
        clear_api_cache()
        st.session_state["recommendations"] = None
        st.session_state["result_context"] = None
        st.rerun()
    st.caption("공식 데이터 출처 · Q-Net")


# =========================================================
# 9. 메인 화면
# =========================================================
st.markdown(
    """
    <div class="hero">
      <div class="hero-kicker">PNU CERTIFICATE COMPASS</div>
      <div class="hero-title">나에게 맞는 국가자격증,<br>PNU 나침반에서 찾아보세요.</div>
      <p class="hero-desc">부산대학교 학생을 위한 전공 맞춤형 국가자격증 탐색 서비스입니다.<br>
      단과대학과 소속 학과를 선택하고, 전공과 연결되는 자격증을 발견해 보세요.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown('<div class="section-title">나에게 맞는 국가자격증 찾기</div>', unsafe_allow_html=True)
st.markdown('<div class="section-desc">단과대학을 먼저 선택하면 해당 대학의 학과만 표시됩니다.</div>', unsafe_allow_html=True)

col1, col2 = st.columns(2)
with col1:
    selected_college = st.selectbox(
        "① 단과대학 선택",
        list(PNU_MAJORS.keys()),
        key="college_select",
        on_change=on_college_change,
    )
with col2:
    available_majors = PNU_MAJORS.get(selected_college, [])
    if "major_select" not in st.session_state or st.session_state["major_select"] not in available_majors:
        st.session_state["major_select"] = available_majors[0] if available_majors else ""
    selected_major = st.selectbox(
        "② 소속 학과 선택",
        available_majors,
        key="major_select",
    )

type_col, button_col = st.columns([1, 1])
with type_col:
    selected_type = st.radio(
        "③ 추천받을 자격증 종류",
        ["국가기술자격", "국가전문자격"],
        horizontal=True,
        key="qualification_type",
    )
with button_col:
    st.write("")
    st.write("")
    recommend_clicked = st.button(
        "맞춤 자격증 추천받기  →",
        type="primary",
        use_container_width=True,
    )

if recommend_clicked:
    st.session_state["recommendations"] = None
    st.session_state["result_context"] = None

    if not selected_major:
        st.warning("소속 학과를 선택해 주세요.")
    elif not get_api_key():
        st.error("Q-Net 인증키를 찾을 수 없습니다. 프로젝트 폴더의 .env 파일을 확인해 주세요.")
    else:
        try:
            with st.spinner("Q-Net 국가자격 정보를 불러오고 전공 연관성을 분석하고 있습니다..."):
                qualifications = get_all_qualifications()

            if not qualifications:
                st.warning("Q-Net에서 조회된 국가자격 정보가 없습니다.")
            else:
                results = recommend_certificates(qualifications, selected_major, selected_type)
                st.session_state["recommendations"] = results
                st.session_state["result_context"] = {
                    "college": selected_college,
                    "major": selected_major,
                    "type": selected_type,
                }
        except Exception as exc:
            st.error(f"자격증 정보를 불러오지 못했습니다: {exc}")

# 선택값이 바뀌었는데 예전 결과가 남아 있으면 혼란을 주므로 결과 조건을 재확인한다.
context = st.session_state.get("result_context")
if context and (
    context["college"] != selected_college
    or context["major"] != selected_major
    or context["type"] != selected_type
):
    st.session_state["recommendations"] = None
    st.session_state["result_context"] = None
    context = None


# =========================================================
# 10. 추천 결과
# =========================================================
recommendations = st.session_state.get("recommendations")
context = st.session_state.get("result_context")

if recommendations is not None and context:
    st.divider()
    st.markdown('<div class="section-title">추천 결과</div>', unsafe_allow_html=True)
    st.markdown(
        f"**{html.escape(context['college'])} · {html.escape(context['major'])}**"
        f"　/　**{html.escape(context['type'])}**"
    )

    metric1, metric2, metric3 = st.columns(3)
    metric1.metric("추천 자격증", f"{len(recommendations)}개")
    metric2.metric("선택한 단과대학", context["college"])
    metric3.metric("자격증 종류", context["type"])

    if not recommendations:
        st.info("선택한 전공과 충분한 연관성이 확인되는 자격증이 없습니다. 관련성이 낮은 자격증을 억지로 추천하지 않습니다.")
    else:
        st.caption(f"전공과의 직접적인 연관성이 확인된 자격증 {len(recommendations)}개를 보여드립니다. 관련성이 낮은 자격증은 추천 목록에서 제외했습니다.")
        search = st.text_input("추천 결과 검색", placeholder="자격증 이름을 검색하세요.", key="result_search")
        visible = [
            result for result in recommendations
            if search.strip().lower() in qualification_name(result["item"]).lower()
        ]

        if not visible:
            st.info("검색어와 일치하는 추천 결과가 없습니다.")

        for rank, result in enumerate(visible, start=1):
            item = result["item"]
            name = qualification_name(item) or "자격증명 정보 없음"
            code = qualification_code(item) or "정보 없음"
            favorite_key = f"{name} ({code})"
            safe_name = html.escape(name)

            st.markdown(
                f"""
                <div class="result-card">
                  <div class="result-kicker">RECOMMENDATION {rank:02d} · MATCH {result['score']}</div>
                  <div class="result-name">{safe_name}</div>
                  <div class="result-meta">{html.escape(context['type'])}　·　종목 코드 {html.escape(code)}</div>
                  <div class="reason-heading">이 자격증을 추천하는 이유</div>
                  {''.join(f'<div class="reason">• {html.escape(reason)}</div>' for reason in result['reasons'])}
                  {''.join(f'<span class="tag">{html.escape(word)}</span>' for word in result['matched'])}
                </div>
                """,
                unsafe_allow_html=True,
            )

            action1, action2 = st.columns([1, 5])
            with action1:
                saved = favorite_key in st.session_state["favorites"]
                if st.button("★ 저장됨" if saved else "☆ 관심 저장", key=f"fav_{code}_{rank}"):
                    if saved:
                        st.session_state["favorites"].remove(favorite_key)
                    else:
                        st.session_state["favorites"].append(favorite_key)
                    st.rerun()

            if context["type"] == "국가기술자격":
                with st.expander(f"{name} 시험정보 확인하기"):
                    render_exam_schedule(item)


# =========================================================
# 11. 하단 안내
# =========================================================
st.markdown(
    """
    <div class="footer">
      <b>PNU CERTIFICATE COMPASS</b><br>
      본 서비스는 Q-Net 국가자격 종목 정보를 바탕으로 전공 연관성을 탐색하는 참고용 서비스입니다.
      추천 순위는 진로 적합도나 합격 가능성을 보장하지 않습니다.<br>
      응시 자격, 시험 일정, 수수료 및 세부 기준은 반드시 Q-Net 공식 안내에서 최종 확인해 주세요.
    </div>
    """,
    unsafe_allow_html=True,
)
