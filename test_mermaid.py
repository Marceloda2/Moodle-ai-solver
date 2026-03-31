import requests
import base64
import time

code = "graph TD\nA[Inicio] --> B(Proceso)"
b64 = base64.b64encode(code.encode("utf-8")).decode("utf-8")
url = f"https://mermaid.ink/img/{b64}"
print(f"URL: {url}")

print("\nProbando /img endpoint...")
t = time.time()
try:
    r = requests.get(url, timeout=10)
    elapsed = time.time() - t
    print(f"Status: {r.status_code}")
    print(f"Tiempo: {elapsed:.2f}s")
    ct = r.headers.get("Content-Type", "?")
    print(f"Content-Type: {ct}")
    print(f"Tamano respuesta: {len(r.content)} bytes")
except requests.exceptions.ReadTimeout:
    print(f"TIMEOUT despues de {time.time()-t:.2f}s")
except requests.exceptions.ConnectionError as e:
    print(f"CONNECTION ERROR: {e}")
except Exception as e:
    print(f"ERROR: {type(e).__name__}: {e}")

print("\nProbando homepage de mermaid.ink...")
try:
    r2 = requests.get("https://mermaid.ink", timeout=5)
    print(f"Homepage status: {r2.status_code}")
except Exception as e:
    print(f"Fallo: {type(e).__name__}: {e}")

print("\nProbando DNS resolution de mermaid.ink...")
import socket
try:
    ip = socket.gethostbyname("mermaid.ink")
    print(f"IP resuelta: {ip}")
except Exception as e:
    print(f"DNS FAIL: {e}")
