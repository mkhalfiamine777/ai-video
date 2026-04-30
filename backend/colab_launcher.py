"""
CogVideoX Colab Launcher — Surgical v3.0 (Hardened)
==================================================
1. Absolute Path Injection.
2. Background Threading for Uvicorn (Colab Friendly).
3. Cloudflared Tunneling.
"""

import subprocess, sys, threading, time, re, os

# --- 1. Environment Setup ---
BASE_PATH = "/content/backend"
sys.path.insert(0, BASE_PATH)
os.chdir(BASE_PATH)

# --- 2. Install Dependencies (If not already present) ---
print("⏳ Preparing Surgical Environment …")
packages = [
    "diffusers>=0.27", "transformers", "accelerate", "imageio", 
    "imageio-ffmpeg", "fastapi", "uvicorn[standard]", "psutil", 
    "optimum-quanto", "safetensors", "sentencepiece"
]
# We use -q to keep logs clean
subprocess.check_call([sys.executable, "-m", "pip", "install", "-q"] + packages)

# --- 3. Cloudflared Tunnel ---
if not os.path.exists("/usr/bin/cloudflared"):
    print("⏳ Installing Cloudflared …")
    subprocess.run("wget -q https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb && dpkg -i cloudflared-linux-amd64.deb", shell=True)

def start_tunnel():
    proc = subprocess.Popen(["cloudflared", "tunnel", "--url", "http://localhost:8000"],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in proc.stdout:
        m = re.search(r"https://[a-z0-9\-]+\.trycloudflare\.com", line)
        if m:
            print(f"\n✅✅✅ BLESSED LINK: {m.group()} ✅✅✅")
            break

threading.Thread(target=start_tunnel, daemon=True).start()

# --- 4. Background Server Execution (The "Engineer" Strategy) ---
def run_server():
    import uvicorn
    # Import inside thread to ensure parent sys.path is used correctly
    from main import app
    print("\n🚀 Surgical Server v3.0 is spinning up in background thread …")
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info", access_log=False)

# Start and keep main thread alive
server_thread = threading.Thread(target=run_server, daemon=True)
server_thread.start()

print("\n📍 System is ready. Waiting for Cloudflare link and Model load …")
print("📍 Note: Model loads VAE and UNet on startup. Text Encoder loads per request.")

# Keep Colab cell running
try:
    while True:
        time.sleep(10)
except KeyboardInterrupt:
    print("\n🛑 Server stopped by user.")
