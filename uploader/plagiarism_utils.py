import zipfile
import requests
import random
import time
import re
import os

# ===================== CONFIG =====================

ALLOWED_EXT = ['.py', '.js', '.java', '.cpp', '.c']
MAX_SNIPPETS_PER_FILE = 5
SNIPPET_LINES = 12
MIN_SNIPPET_LENGTH = 60

GITHUB_TOKEN = ""

SEARCH_CACHE = {}
GITHUB_URL = "https://api.github.com/search/code"


# ===================== ZIP EXTRACTION =====================

def extract_code_files(zip_file):
    files = {}

    with zipfile.ZipFile(zip_file) as zf:
        for name in zf.namelist():

            if any(x in name.lower() for x in
                   ['node_modules', 'dist', 'build', '__pycache__']):
                continue

            if any(name.endswith(ext) for ext in ALLOWED_EXT):
                try:
                    with zf.open(name) as f:
                        files[name] = f.read().decode('utf-8', errors='ignore')
                except Exception:
                    pass

    return files


# ===================== SNIPPET LOGIC =====================

def is_interesting(snippet):
    keywords = [
        'def ', 'class ', 'return ', 'if ', 'for ', 'while ',
        '{', '}', '=', '=>'
    ]
    return sum(k in snippet for k in keywords) >= 3


def extract_snippets(code):
    lines = [l.rstrip() for l in code.splitlines() if l.strip()]
    snippets = []

    for i in range(0, len(lines) - SNIPPET_LINES + 1):
        block = '\n'.join(lines[i:i + SNIPPET_LINES])

        if len(block) < MIN_SNIPPET_LENGTH:
            continue

        if not is_interesting(block):
            continue

        snippets.append(block)

    if len(snippets) > MAX_SNIPPETS_PER_FILE:
        snippets = random.sample(snippets, MAX_SNIPPETS_PER_FILE)

    return snippets


# ===================== GITHUB SEARCH =====================

def smart_github_request(params):

    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {GITHUB_TOKEN}"
    }

    while True:
        r = requests.get(
            GITHUB_URL,
            headers=headers,
            params=params,
            timeout=15
        )

        print("STATUS:", r.status_code)

        if r.status_code == 200:
            return r

        if r.status_code == 403:
            remaining = int(r.headers.get("X-RateLimit-Remaining", 0))

            if remaining == 0:
                reset = int(r.headers.get("X-RateLimit-Reset", time.time()+60))
                sleep_time = max(reset - time.time(), 5)

                print(f"Rate limited. Sleeping {int(sleep_time)} sec...")
                time.sleep(sleep_time)
                continue

        if r.status_code == 429:
            retry = int(r.headers.get("Retry-After", 10))
            print(f"Retry after {retry}s")
            time.sleep(retry)
            continue

        print("GitHub error:", r.status_code, r.text[:200])
        return None


# ===================== QUERY BUILDER =====================

def build_query(snippet):
    lines = snippet.split('\n')
    clean = [l.strip() for l in lines if l.strip()]

    if not clean:
        return None

    # pick a strong line (prefer function or logic lines)
    candidates = [
        l for l in clean
        if any(k in l for k in ['def ', 'return ', 'for ', 'while ', '='])
    ]

    if not candidates:
        return None

    # choose a good representative line
    line = random.choice(candidates)

    if len(line) < 20:
        return None

    return f'"{line}"'

# ===================== SEARCH =====================

def search_snippet(snippet):

    if snippet in SEARCH_CACHE:
        return SEARCH_CACHE[snippet]

    query = build_query(snippet)

    if not query:
        SEARCH_CACHE[snippet] = False
        return False

    print("QUERY:", query)

    params = {
        "q": query + " language:python",
        "per_page": 5
    }

    r = smart_github_request(params)

    if not r:
        SEARCH_CACHE[snippet] = False
        return False

    data = r.json()
    total = data.get("total_count", 0)

    print("MATCHES:", total)

    # 🔥 stricter threshold to avoid noise
    found = total > 3

    SEARCH_CACHE[snippet] = found

    time.sleep(2)

    return found


def batch_search(snippets):
    results = []

    for snippet in snippets:
        result = search_snippet(snippet)
        results.append(result)

    return results


# ===================== REPORT =====================

def calculate_report(files_dict):

    total = 0
    matched = 0

    for filename, code in files_dict.items():

        print("\nScanning:", filename)

        snippets = extract_snippets(code)

        print("Snippets found:", len(snippets))

        results = batch_search(snippets)

        total += len(results)
        matched += sum(results)

    if total == 0:
        return {
            "original": 100.0,
            "copied": 0.0,
            "cloned": 0.0
        }

    copied = round((matched / total) * 100, 2)

    return {
        "original": round(100 - copied, 2),
        "copied": copied,
        "cloned": 0.0
    }