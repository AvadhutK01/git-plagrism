import zipfile
import requests
import random
import time
import re
import os

# ===================== CONFIG =====================

ALLOWED_EXT = ['.py', '.js', '.java', '.cpp', '.c']
MAX_SNIPPETS_PER_FILE = 5
SNIPPET_LINES = 10
MIN_SNIPPET_LENGTH = 80

GITHUB_TOKEN = ""

SEARCH_CACHE = {}
GITHUB_URL = "https://api.github.com/search/code"

# safe batching size (keeps query under GitHub limits)
MAX_TERMS_PER_QUERY = 4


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
        'def ', 'class ', 'import ', 'return ',
        '{', '}', '=', '=>', 'new '
    ]
    return sum(k in snippet for k in keywords) >= 2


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

        print(r)
        # SUCCESS
        if r.status_code == 200:
            return r

        # RATE LIMITED
        if r.status_code == 403:

            remaining = int(r.headers.get("X-RateLimit-Remaining", 0))

            if remaining == 0:
                reset = int(r.headers.get("X-RateLimit-Reset", time.time()+60))
                sleep_time = max(reset - time.time(), 5)

                print(f"Rate limited. Sleeping {int(sleep_time)} sec...")
                time.sleep(sleep_time)
                continue

        # secondary rate limit
        if r.status_code == 429:
            retry = int(r.headers.get("Retry-After", 10))
            print(f"Retry after {retry}s")
            time.sleep(retry)
            continue

        # other errors
        print("GitHub error:", r.status_code, r.text[:200])
        return None


def batch_search(snippets):
    """
    Search multiple snippets in ONE query using OR
    """

    results = []

    for i in range(0, len(snippets), MAX_TERMS_PER_QUERY):

        batch = snippets[i:i + MAX_TERMS_PER_QUERY]

        query_parts = []

        for snippet in batch:

            if snippet in SEARCH_CACHE:
                results.append(SEARCH_CACHE[snippet])
                continue

            words = re.findall(r'\w+', snippet)

            if len(words) < 6:
                SEARCH_CACHE[snippet] = False
                results.append(False)
                continue

            phrase = " ".join(words[:6])
            query_parts.append(f'"{phrase}"')

        if not query_parts:
            continue

        query = " OR ".join(query_parts)

        params = {
            "q": query,
            "per_page": 1
        }

        r = smart_github_request(params)

        if not r:
            results.extend([False] * len(batch))
            continue

        print(r.json())

        found = r.json().get("total_count", 0) > 0

        for snippet in batch:
            SEARCH_CACHE[snippet] = found
            results.append(found)

        # small delay to avoid secondary limits
        time.sleep(2)

    return results


# ===================== REPORT =====================

def calculate_report(files_dict):

    total = 0
    matched = 0

    for filename, code in files_dict.items():

        print("Scanning:", filename)

        snippets = extract_snippets(code)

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


# ===================== RUN =====================

if __name__ == "__main__":

    zip_path = "your_zip_here.zip"

    files = extract_code_files(zip_path)

    report = calculate_report(files)

    print("\nFINAL REPORT:")
    print(report)
