
import os
import xml.etree.ElementTree as ET
from pathlib import Path

import requests
import streamlit as st


# =========================================================
# 1. API 주소
# =========================================================

QUALIFICATION_LIST_URL = (
    "http://openapi.q-net.or.kr/api/service/rest/"
    "InquiryListNationalQualifcationSVC/getList"
)

TECHNICAL_EXAM_URL = (
    "http://openapi.q-net.or.kr/api/service/rest/"
    "InquiryTestInformationNTQSVC/getJMList"
)


# =========================================================
# 2. 인증키 읽기
# =========================================================

def get_api_key():
    """
    프로젝트 폴더의 .env 파일에서 Q-Net 인증키를 읽는다.

    지원하는 형식:
    key=인증키
    QNET_API_KEY=인증키
    SERVICE_KEY=인증키
    serviceKey=인증키
    """

    env_path = Path(__file__).resolve().parent / ".env"

    if env_path.exists():
        try:
            with open(env_path, "r", encoding="utf-8-sig") as file:
                for line in file:
                    line = line.strip()

                    if not line or line.startswith("#"):
                        continue

                    if "=" not in line:
                        continue

                    key_name, key_value = line.split("=", 1)

                    key_name = key_name.strip().lower()
                    key_value = key_value.strip().strip('"').strip("'")

                    if key_name in [
                        "key",
                        "qnet_api_key",
                        "service_key",
                        "servicekey",
                    ] and key_value:
                        return key_value

        except OSError:
            pass

    # 환경변수도 확인
    for env_name in [
        "QNET_API_KEY",
        "SERVICE_KEY",
        "serviceKey",
        "key",
    ]:
        value = os.getenv(env_name)

        if value:
            return value.strip()

    return ""


# =========================================================
# 3. XML 파싱
# =========================================================

def parse_xml(xml_text):
    try:
        root = ET.fromstring(xml_text)

    except ET.ParseError as error:
        raise RuntimeError(
            f"Q-Net 응답 XML을 읽을 수 없습니다: {error}"
        )

    result_code = root.findtext(
        ".//header/resultCode",
        default="",
    )

    result_message = root.findtext(
        ".//header/resultMsg",
        default="",
    )

    if result_code and result_code not in ["00", "0000"]:
        raise RuntimeError(
            f"Q-Net API 오류: {result_code} - {result_message}"
        )

    items = []

    for item in root.findall(".//items/item"):
        record = {}

        for child in list(item):
            record[child.tag] = (
                child.text.strip()
                if child.text
                else ""
            )

        items.append(record)

    return items


# =========================================================
# 4. 공통 API 요청
# =========================================================

def request_xml(url, params):
    api_key = get_api_key()

    if not api_key:
        raise RuntimeError(
            "Q-Net 인증키가 없습니다. "
            "프로젝트 폴더의 .env 파일을 확인해 주세요."
        )

    request_params = {
        "serviceKey": api_key,
        **params,
    }

    try:
        response = requests.get(
            url,
            params=request_params,
            timeout=(10, 30),
        )

        response.raise_for_status()

    except requests.exceptions.Timeout:
        raise RuntimeError(
            "Q-Net 서버 응답 시간이 초과되었습니다."
        )

    except requests.exceptions.RequestException as error:
        raise RuntimeError(
            f"Q-Net 서버에 연결할 수 없습니다: {error}"
        )

    return response.text


# =========================================================
# 5. 전체 국가자격 목록 조회
# =========================================================

@st.cache_data(ttl=3600, show_spinner=False)
def get_all_qualifications():
    all_items = []

    page_no = 1
    num_of_rows = 1000

    while True:
        params = {
            "pageNo": page_no,
            "numOfRows": num_of_rows,
        }

        xml_text = request_xml(
            QUALIFICATION_LIST_URL,
            params,
        )

        items = parse_xml(xml_text)

        if not items:
            break

        all_items.extend(items)

        if len(items) < num_of_rows:
            break

        page_no += 1

        # 비정상적으로 많은 페이지 요청 방지
        if page_no > 20:
            break

    # 종목 코드 기준 중복 제거
    unique_items = {}
    no_code_items = []

    for item in all_items:
        code = (
            item.get("jmcd")
            or item.get("jmfldcd")
            or item.get("jmCd")
            or ""
        ).strip()

        if code:
            unique_items[code] = item
        else:
            no_code_items.append(item)

    result = list(unique_items.values()) + no_code_items

    return result


# =========================================================
# 6. 국가기술자격 시험정보 조회
# =========================================================

@st.cache_data(ttl=3600, show_spinner=False)
def get_technical_exam_information(jm_code):
    if not jm_code:
        return []

    params = {
        "jmCd": str(jm_code).strip(),
    }

    xml_text = request_xml(
        TECHNICAL_EXAM_URL,
        params,
    )

    return parse_xml(xml_text)


# =========================================================
# 7. API 캐시 초기화
# =========================================================

def clear_api_cache():
    get_all_qualifications.clear()
    get_technical_exam_information.clear()
