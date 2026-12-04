# http_client.py — HTTP-клиент для MOEX ISS
import time
import urllib3
import requests
import streamlit as st
from requests.adapters import HTTPAdapter, Retry

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

@st.cache_resource(show_spinner=False)
def _session() -> requests.Session:
    s = requests.Session()
    s.verify = False
    s.headers.update({"User-Agent": "moex-options-desk/1.0", "Accept": "application/json, */*"})
    s.mount("https://", HTTPAdapter(
        max_retries=Retry(total=3, backoff_factor=0.5, status_forcelist=(429, 500, 502, 503, 504)),
        pool_maxsize=8))
    return s

def iss_get(url, params=None, timeout=20):
    for attempt in range(3):
        try:
            r = _session().get(url, params=params, timeout=timeout)
            r.raise_for_status()
            return r
        except requests.exceptions.RequestException:
            if attempt == 2:
                return None
            time.sleep(0.7 * (attempt + 1))
    return None

def iss_get_json(url, params=None, timeout=20):
    r = iss_get(url, params=params, timeout=timeout)
    if r is None:
        return None
    try:
        return r.json()
    except Exception:
        return None
