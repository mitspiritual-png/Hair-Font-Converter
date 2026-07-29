import urllib.request
import json
import random
import time
import threading
from urllib.error import URLError
import ssl

try:
    ssl._create_default_https_context = ssl._create_unverified_context
except AttributeError:
    pass

class ProxyManager:
    def __init__(self):
        self.working_proxies = []
        self.lock = threading.Lock()
        self.last_fetch_time = 0
        self.target_url = "https://api2.pramukhfontconverter.com/freeweb/convert"
        self.headers = {
            'Content-Type': 'application/json',
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Origin': 'https://www.pramukhfontconverter.com',
            'Referer': 'https://www.pramukhfontconverter.com/'
        }
        # Start initial background fetch & test
        self.refresh_proxies()

    def fetch_proxies_from_source(self):
        proxyscrape_url = "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=http&timeout=2000&country=all&ssl=all&anonymity=all"
        try:
            req = urllib.request.Request(proxyscrape_url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=5) as response:
                content = response.read().decode('utf-8').strip()
                proxy_list = content.split('\r\n')
                if not proxy_list or len(proxy_list) == 1 and proxy_list[0] == '':
                    proxy_list = content.split('\n')
                # Filter out empty entries
                proxy_list = [p.strip() for p in proxy_list if p.strip()]
                return proxy_list
        except Exception as e:
            print(f"[ProxyManager] Error fetching public proxies: {e}")
            return []

    def test_proxy(self, proxy_str):
        # We perform an init conversion call using the proxy
        pfc_init = {
            "Language": "hindi",
            "FromFont": "unicode",
            "ToFont": "unicode",
            "Data": "",
            "Context": "",
            "RemainingAttemptCount": -1,
            "MaxChar": 200
        }
        proxy_handler = urllib.request.ProxyHandler({'http': proxy_str, 'https': proxy_str})
        opener = urllib.request.build_opener(proxy_handler)
        req = urllib.request.Request(self.target_url, data=json.dumps(pfc_init).encode('utf-8'), headers=self.headers, method='POST')
        try:
            with opener.open(req, timeout=3) as r:
                res = json.loads(r.read().decode('utf-8'))
                if res.get("StatusCode") == 200:
                    return True
        except Exception:
            pass
        return False

    def refresh_proxies(self):
        current_time = time.time()
        # Avoid fetching more than once every 2 minutes
        if current_time - self.last_fetch_time < 120 and len(self.working_proxies) > 0:
            return
        
        print("[ProxyManager] Fetching new proxies...")
        raw_list = self.fetch_proxies_from_source()
        if not raw_list:
            return

        self.last_fetch_time = current_time
        
        # Test a subset of them concurrently using threads
        tested_working = []
        threads = []
        
        # We will test the first 60 proxies to find a few working ones quickly
        candidates = raw_list[:60]
        
        def test_worker(p):
            if self.test_proxy(p):
                with self.lock:
                    tested_working.append(p)
                    print(f"[ProxyManager] Found working proxy: {p}")

        for p in candidates:
            t = threading.Thread(target=test_worker, args=(p,))
            t.daemon = True
            t.start()
            threads.append(t)
            
        # Wait for all threads to finish or time out
        for t in threads:
            t.join(timeout=4.0)

        with self.lock:
            # Merge existing and newly found working proxies
            combined = list(set(self.working_proxies + tested_working))
            self.working_proxies = combined
            print(f"[ProxyManager] Refresh complete. Total working proxies: {len(self.working_proxies)}")

    def get_proxy_opener(self):
        with self.lock:
            if not self.working_proxies or len(self.working_proxies) < 3:
                # Trigger an async refresh
                threading.Thread(target=self.refresh_proxies).start()
            
            if self.working_proxies:
                proxy = random.choice(self.working_proxies)
                proxy_handler = urllib.request.ProxyHandler({'http': proxy, 'https': proxy})
                opener = urllib.request.build_opener(proxy_handler)
                return opener, proxy
            else:
                # No working proxies, fallback to direct
                return urllib.request.build_opener(), None

    def execute_convert_request(self, payload):
        max_retries = 5
        attempt = 0
        
        while attempt < max_retries:
            opener, proxy = self.get_proxy_opener()
            req = urllib.request.Request(self.target_url, data=json.dumps(payload).encode('utf-8'), headers=self.headers, method='POST')
            try:
                # Use proxy or direct opener
                with opener.open(req, timeout=4) as r:
                    res = json.loads(r.read().decode('utf-8'))
                    return res
            except Exception as e:
                attempt += 1
                if proxy:
                    print(f"[ProxyManager] Proxy {proxy} failed ({e}). Removing from list.")
                    with self.lock:
                        if proxy in self.working_proxies:
                            self.working_proxies.remove(proxy)
                # Small delay before retry
                time.sleep(0.2)
                
        # If all retries failed, fallback to direct connection
        print("[ProxyManager] All retries with proxies failed. Attempting direct connection.")
        try:
            req = urllib.request.Request(self.target_url, data=json.dumps(payload).encode('utf-8'), headers=self.headers, method='POST')
            with urllib.request.urlopen(req, timeout=5) as r:
                return json.loads(r.read().decode('utf-8'))
        except Exception as e:
            print(f"[ProxyManager] Direct fallback failed: {e}")
            return None

    def single_conversion(self, language, from_font, to_font, text):
        """Converts a single block of text up to 180 chars by initializing a new session on the fly."""
        # 1. Init request to establish attempts bucket
        init_payload = {
            "Language": language,
            "FromFont": "unicode",
            "ToFont": "unicode",
            "Data": "",
            "Context": "",
            "RemainingAttemptCount": -1,
            "MaxChar": 200
        }
        res_init = self.execute_convert_request(init_payload)
        if not res_init:
            return ""
            
        remaining = res_init.get("RemainingAttemptCount", 20)
        
        # 2. Convert request
        conv_payload = {
            "Language": language,
            "FromFont": from_font,
            "ToFont": to_font,
            "Data": text,
            "Context": "txtUnicode",
            "RemainingAttemptCount": remaining,
            "MaxChar": 200
        }
        res_conv = self.execute_convert_request(conv_payload)
        if res_conv and res_conv.get("StatusCode") == 200:
            return res_conv.get("ConvertedData", "")
        return ""

    def chunk_line(self, line_text, max_len=170):
        """Splits a single line of text into space-bounded chunks of max_len characters."""
        if not line_text:
            return []
        
        words = line_text.split(' ')
        chunks = []
        current_chunk = []
        current_len = 0
        
        for w in words:
            # If word itself is longer than max_len (rare), we must force-split it
            if len(w) > max_len:
                if current_chunk:
                    chunks.append(" ".join(current_chunk))
                    current_chunk = []
                    current_len = 0
                # Slice the word
                for idx in range(0, len(w), max_len):
                    chunks.append(w[idx:idx+max_len])
                continue
                
            # If adding this word exceeds max_len, push current_chunk and start fresh
            if current_len + len(w) + (1 if current_chunk else 0) > max_len:
                chunks.append(" ".join(current_chunk))
                current_chunk = [w]
                current_len = len(w)
            else:
                current_chunk.append(w)
                current_len += len(w) + (1 if len(current_chunk) > 1 else 0)
                
        if current_chunk:
            chunks.append(" ".join(current_chunk))
            
        return chunks

    def convert(self, language, from_font, to_font, text):
        """Public API to convert arbitrary length text. Handles lines, words chunking, and parallel conversion."""
        if not text:
            return ""
            
        lines = text.split('\n')
        converted_lines = []
        
        for line in lines:
            if not line.strip():
                converted_lines.append("")
                continue
                
            chunks = self.chunk_line(line)
            converted_chunks = []
            
            for chunk in chunks:
                conv = self.single_conversion(language, from_font, to_font, chunk)
                if conv:
                    converted_chunks.append(conv)
                else:
                    # In case of failure, keep the original text so we don't lose user data
                    converted_chunks.append(chunk)
                    
            converted_lines.append(" ".join(converted_chunks))
            
        return "\n".join(converted_lines)

# Create a default instance for easy import
proxy_manager = ProxyManager()
