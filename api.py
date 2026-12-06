import os
import xml.etree.ElementTree as ET
from pathlib import Path

import requests
import streamlit as st


BASE_DIR = Path(__file__).resolve().parent
QUALIFICATION_URL = (
    "http://openapi.q-net.or.kr/api/service/rest/"
    "InquiryListNationalQualifcationSVC/getList"
)
EXAM_URL = (
    "http://openapi.q-net.or.kr/api/service/rest/"
    "InquiryTestInformationNTQSVC/getJMList"
)
TIMEOUT = 18

API_KEY_NAMES = (
    "QNET_API_KEY",
    "SERVICE_KEY",
    "serviceKey",
    "key",
    "API_KEY",
)


def _load_env_file():
    """로컬 실행 시 프로젝트 폴더의 .env 파일을 읽는다."""
    env_path = BASE_DIR / ".env"
    if not env_path.exists():
        return

    try:
        for raw_line in env_path.read_text(encoding="utf-8-sig").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue

            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")

            if key and value and key not in os.environ:
                os.environ[key] = value
    except OSError:
        pass


def _get_streamlit_secret():
    """Streamlit Community Cloud의 Secrets에서 Q-Net 키를 찾는다."""
    try:
        secrets = st.secrets

        # 가장 권장하는 형식: QNET_API_KEY = "발급받은 키"
        for name in API_KEY_NAMES:
            value = secrets.get(name, "")
            if value:
                return str(value).strip()

        # 선택적으로 [qnet] 섹션에 넣은 경우도 지원한다.
        qnet_section = secrets.get("qnet", {})
        if hasattr(qnet_section, "get"):
            for name in API_KEY_NAMES:
                value = qnet_section.get(name, "")
                if value:
                    return str(value).strip()

    except Exception:
        # 로컬 환경에서 Streamlit Secrets 파일이 없는 경우를 허용한다.
        pass

    return ""


def get_api_key():
    """
    배포 환경에서는 Streamlit Secrets를 우선 사용하고,
    로컬 환경에서는 환경변수 또는 .env 파일을 사용한다.
    """
    secret_key = _get_streamlit_secret()
    if secret_key:
        return secret_key

    _load_env_file()

    for name in API_KEY_NAMES:
        value = os.getenv(name, "").strip()
        if value:
            return value

    return ""


def _xml_to_dict(element):
    children = list(element)
    if not children:
        return (element.text or "").strip()

    result = {}
    for child in children:
        value = _xml_to_dict(child)
        if child.tag in result:
            if not isinstance(result[child.tag], list):
                result[child.tag] = [result[child.tag]]
            result[child.tag].append(value)
        else:
            result[child.tag] = value
    return result


def _extract_items(payload):
    """Q-Net XML/JSON 응답에서 item 목록을 최대한 안전하게 추출한다."""
    if isinstance(payload, list):
        return [x for x in payload if isinstance(x, dict)]

    if not isinstance(payload, dict):
        return []

    if "item" in payload:
        item = payload["item"]
        if isinstance(item, list):
            return [x for x in item if isinstance(x, dict)]
        if isinstance(item, dict):
            return [item]

    for value in payload.values():
        found = _extract_items(value)
        if found:
            return found

    return []


def _request_items(url, params):
    response = requests.get(url, params=params, timeout=TIMEOUT)
    response.raise_for_status()

    content_type = response.headers.get("Content-Type", "").lower()
    body = response.text.strip()

    if not body:
        return []

    if "json" in content_type or body.startswith("{") or body.startswith("["):
        data = response.json()
    else:
        root = ET.fromstring(response.content)
        data = _xml_to_dict(root)

    # OpenAPI 오류 응답을 빈 목록으로 숨기지 않고 원인을 알려준다.
    result_code = ""
    result_msg = ""

    if isinstance(data, dict):
        response_node = data.get("response", data)
        if isinstance(response_node, dict):
            header = response_node.get("header", {})
            if isinstance(header, dict):
                result_code = str(header.get("resultCode", "") or "")
                result_msg = str(header.get("resultMsg", "") or "")

    if result_code and result_code not in ("00", "0000", "NORMAL_SERVICE"):
        raise RuntimeError(
            f"Q-Net API 응답 오류 ({result_code}): "
            f"{result_msg or '응답을 확인해 주세요.'}"
        )

    return _extract_items(data)


@st.cache_data(ttl=3600, show_spinner=False)
def get_all_qualifications():
    """국가자격 종목 목록을 페이지 단위로 조회한다."""
    api_key = get_api_key()

    if not api_key:
        raise RuntimeError(
            "Q-Net 인증키를 찾을 수 없습니다. "
            "Streamlit Cloud에서는 App settings의 Secrets에 "
            'QNET_API_KEY = "발급받은 인증키"를 등록하고, '
            "로컬에서는 프로젝트 폴더의 .env 파일을 확인해 주세요."
        )

    all_items = []
    page_no = 1
    rows_per_page = 1000

    while page_no <= 20:
        params = {
            "serviceKey": api_key,
            "pageNo": page_no,
            "numOfRows": rows_per_page,
        }

        items = _request_items(QUALIFICATION_URL, params)

        if not items:
            break

        all_items.extend(items)

        if len(items) < rows_per_page:
            break

        page_no += 1

    # 종목코드가 있는 경우 코드 기준으로 중복을 제거한다.
    unique = {}

    for item in all_items:
        if not isinstance(item, dict):
            continue

        code = str(
            item.get("jmcd")
            or item.get("jmfldcd")
            or item.get("jmCd")
            or ""
        ).strip()

        name = str(
            item.get("jmfldnm")
            or item.get("qualname")
            or ""
        ).strip()

        key = code or name

        if key:
            unique[key] = item

    return list(unique.values())


@st.cache_data(ttl=1800, show_spinner=False)
def get_technical_exam_information(jm_code):
    """종목코드에 해당하는 국가기술자격 시험정보를 조회한다."""
    api_key = get_api_key()

    if not api_key:
        raise RuntimeError(
            "Q-Net 인증키를 찾을 수 없습니다. "
            "Streamlit Cloud의 Secrets 설정을 확인해 주세요."
        )

    params = {
        "serviceKey": api_key,
        "jmCd": str(jm_code).strip(),
    }

    return _request_items(EXAM_URL, params)


def clear_api_cache():
    """자격증 및 시험정보 캐시를 비운다."""
    st.cache_data.clear()
