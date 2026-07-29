import urllib.request
import urllib.parse
import json
import time

# Create a cookie jar to maintain session
cookie_processor = urllib.request.HTTPCookieProcessor()
opener = urllib.request.build_opener(cookie_processor)
urllib.request.install_opener(opener)

base_url = "http://127.0.0.1:5001"

def test_homepage():
    print("Testing homepage...")
    try:
        with urllib.request.urlopen(f"{base_url}/") as response:
            html = response.read().decode('utf-8')
            print("  [SUCCESS] Homepage loaded, size:", len(html))
            return True
    except Exception as e:
        print("  [FAILED] Homepage failed to load:", e)
        return False

def test_login(username, password):
    print(f"Testing login for {username}...")
    login_data = urllib.parse.urlencode({
        "username": username,
        "password": password
    }).encode('utf-8')
    
    req = urllib.request.Request(f"{base_url}/login", data=login_data, method="POST")
    try:
        with urllib.request.urlopen(req) as response:
            html = response.read().decode('utf-8')
            # Check if redirected back to home and contains logout link
            if "Logout" in html or "Premium:" in html:
                print(f"  [SUCCESS] Logged in successfully as {username}!")
                return True
            else:
                print("  [FAILED] Login did not show logged-in state.")
                return False
    except Exception as e:
        print("  [FAILED] Login failed:", e)
        return False

def test_conversion(language, from_font, to_font, text):
    print(f"Testing conversion of '{text}' from {from_font} to {to_font}...")
    payload = {
        "language": language,
        "from_font": from_font,
        "to_font": to_font,
        "text": text
    }
    
    req = urllib.request.Request(
        f"{base_url}/api/convert",
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json'},
        method="POST"
    )
    
    try:
        with urllib.request.urlopen(req) as response:
            res_data = json.loads(response.read().decode('utf-8'))
            if res_data.get("success"):
                print("  [SUCCESS] Conversion successful! Converted text:", res_data.get("converted_text"))
                return True
            else:
                print("  [FAILED] Conversion API returned error:", res_data.get("error"))
                return False
    except Exception as e:
        print("  [FAILED] Conversion request failed:", e)
        return False

if __name__ == "__main__":
    time.sleep(2)  # Wait for server to find proxies and bind to port
    h = test_homepage()
    if h:
        l = test_login("testuser", "password123")
        if l:
            # Test a small conversion
            test_conversion("hindi", "krutidev", "unicode", "jke jke")
            # Test a large conversion (longer than 200 chars to test chunking!)
            large_text = "jke jke jke jke jke jke jke jke jke jke " * 8  # 320 characters
            test_conversion("hindi", "krutidev", "unicode", large_text)
