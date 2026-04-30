import asyncio
import websockets
import json
import time

async def simulate_user(user_id, token):
    # استخدام الرابط السحابي مع التوكن الحقيقي للمحاكاة
    uri = f"ws://localhost:3000/ws/dashboard?token={token}"
    try:
        async with websockets.connect(uri) as websocket:
            start_time = time.time()
            # في انتظار رسالة ترحيب أو تحديث
            msg = await websocket.recv()
            latency = time.time() - start_time
            print(f"User {user_id}: ✅ Connected. Latency: {latency:.4f}s")
    except Exception as e:
        print(f"User {user_id}: ❌ Failed (Check JWT Token) - {e}")

async def run_stress_test(count=50):
    print("🔑 Stress Test Tip: Get a real token from /api/v1/login first!")
    token = input("Enter a valid JWT token to start simulation: ").strip()
    
    print(f"🚀 Starting Stress Test with {count} concurrent users...")
    tasks = [simulate_user(i, token) for i in range(count)]
    await asyncio.gather(*tasks)

if __name__ == "__main__":
    asyncio.run(run_stress_test())
