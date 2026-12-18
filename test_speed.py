# test_speed.py
import os, time, json, urllib.request, tomllib

# 1. Tìm và nạp key từ .streamlit/secrets.toml hoặc secret.toml
toml_paths = [
    os.path.join(".streamlit", "secrets.toml"),
    os.path.join(".streamlit", "secret.toml"),
    os.path.join("..", ".streamlit", "secrets.toml"),
]

secrets = {}
for p in toml_paths:
    if os.path.exists(p):
        print(f"[INFO] Đã nạp key từ: {os.path.abspath(p)}")
        with open(p, "rb") as f:
            data = tomllib.load(f)
            # Làm phẳng dictionary nếu key nằm trong section như [api_keys]
            for k, v in data.items():
                if isinstance(v, dict):
                    secrets.update(v)
                else:
                    secrets[k] = v

# Tự động nhận diện tên biến key bất kể đặt tên hoa/thường
def find_key(keywords):
    for k, v in secrets.items():
        if any(kw in k.upper() for kw in keywords) and isinstance(v, str) and len(v) > 10:
            return v
    return None

GEMINI_KEY = find_key(["GEMINI", "GOOGLE"])
NVIDIA_KEY = find_key(["NVIDIA", "NIM"])
OPENROUTER_KEY = find_key(["OPENROUTER"])

print(f"[INFO] Tìm thấy: Gemini={'Có' if GEMINI_KEY else 'Không'} | NVIDIA={'Có' if NVIDIA_KEY else 'Không'} | OpenRouter={'Có' if OPENROUTER_KEY else 'Không'}")
print("-" * 68)

def test_openai_compat(name, url, key, model):
    if not key: return
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    data = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": "Write 1 line python print('ok')"}],
        "max_tokens": 30
    }).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers)
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            resp.read()
            print(f"[OK]  {name:42} | {time.time() - t0:5.2f}s")
    except Exception as e:
        print(f"[ERR] {name:42} | {time.time() - t0:5.2f}s | {str(e)[:45]}")

def test_gemini(model):
    if not GEMINI_KEY: return
    url = f"https://googleapis.com{model}:generateContent?key={GEMINI_KEY}"
    data = json.dumps({
        "contents": [{"parts": [{"text": "Write 1 line python print('ok')"}]}],
        "generationConfig": {"maxOutputTokens": 30}
    }).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            resp.read()
            print(f"[OK]  Gemini: {model:34} | {time.time() - t0:5.2f}s")
    except Exception as e:
        print(f"[ERR] Gemini: {model:34} | {time.time() - t0:5.2f}s | {str(e)[:45]}")

# Chạy đo tốc độ đồng loạt
for m in ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-3.8-flash", "gemini-3.5-flash-lite"]:
    test_gemini(m)

for m in [
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "nvidia/nemotron-3-ultra-550b-a55b",
    "qwen/qwen2.5-coder-32b-instruct",
    "meta/llama-3.3-70b-instruct",
    "moonshotai/kimi-k3.1-pro"
]:
    test_openai_compat(f"NIM: {m.split('/')[-1]}", "https://nvidia.com", NVIDIA_KEY, m)

for m in [
    "deepseek/deepseek-chat-v3-0324:free",
    "qwen/qwen3-coder:free",
    "google/gemma-3-27b-it:free"
]:
    test_openai_compat(f"OR: {m.split('/')[-1]}", "https://openrouter.ai", OPENROUTER_KEY, m)
