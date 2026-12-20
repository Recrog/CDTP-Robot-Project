"""Denge robotu API v1 yerel simülatörü (ESP32 firmware'inin ağ arayüzünün taklidi).

Telefon, gerçek robota bağlanır gibi bu PC'ye bağlanır: aynı Wi-Fi, düz http/ws, internet yok.
Mobil uygulamada adres: http://<PC-IP>:8080

  python tools/robot_api_sim.py                # firmware gibi: batarya/şarj alanı YOK
  python tools/robot_api_sim.py --battery      # battery + charging alanlarını da yayınla
  python tools/robot_api_sim.py --port 8080

Uç noktalar (docs/api.md ile aynı): POST /api/session, GET /api/state, GET /ws
(subscribe → ~10 Hz {"type":"state","data":{...}}), POST /api/heartbeat.
Her 10 s'de bir istatistik yazar (bağlı WS istemcisi, gönderilen mesaj, en büyük gönderim aralığı).
"""
import argparse
import asyncio
import json
import math
import secrets
import time

from aiohttp import web, WSMsgType

T0 = time.monotonic()
ARGS = None
SESSIONS = {}
STATS = {"sent": 0, "clients": 0, "polls": 0}


def now_ms():
    return int((time.monotonic() - T0) * 1000)


def state():
    t = time.monotonic() - T0
    d = {
        "timeMs": now_ms(), "mode": "balance", "armed": True, "calibrated": True, "calibrating": False,
        "busy": False, "fault": "none",
        "pitch": round(1.5 * math.sin(t * 0.8), 2), "pitchRef": 0.0,
        "distance": round(0.5 * math.sin(t * 0.1), 3), "speed": round(0.05 * math.cos(t * 0.1), 3),
        "yaw": round((t * 5) % 360, 1), "yawRate": 0.0, "wifiRssi": -50,
        "api": {"version": 1},
    }
    if ARGS.battery:
        d["battery"] = max(0, 100 - int(t / 30))
        d["charging"] = int(t / 20) % 2 == 1  # 20 s şarjda değil / 20 s şarjda
    return d


async def session(_):
    c = secrets.token_hex(8)
    SESSIONS[c] = time.monotonic()
    return web.json_response({"client": c, "leaseMs": 2500, "apiVersion": 1})


async def get_state(_):
    STATS["polls"] += 1
    return web.json_response(state())


async def heartbeat(_):
    return web.json_response({"ok": True})


async def ws_handler(req):
    ws = web.WebSocketResponse(compress=False)
    await ws.prepare(req)
    STATS["clients"] += 1
    peer = req.remote
    print(f"[{now_ms()/1000:7.1f}] WS bağlandı {peer}")
    subscribed = asyncio.Event()

    async def reader():
        async for msg in ws:
            if msg.type == WSMsgType.TEXT:
                try:
                    o = json.loads(msg.data)
                except ValueError:
                    continue
                if o.get("type") == "subscribe":
                    if o.get("client") not in SESSIONS:
                        await ws.send_json({"type": "error", "error": "session_expired"})
                    else:
                        subscribed.set()

    rt = asyncio.create_task(reader())
    try:
        await asyncio.wait_for(subscribed.wait(), 5)
        while not ws.closed:
            await ws.send_str(json.dumps({"type": "state", "data": state()}))
            STATS["sent"] += 1
            await asyncio.sleep(0.1)
    except (asyncio.TimeoutError, ConnectionResetError):
        pass
    finally:
        rt.cancel()
        STATS["clients"] -= 1
        print(f"[{now_ms()/1000:7.1f}] WS kapandı {peer}")
    return ws


async def stats_loop():
    last = 0
    while True:
        await asyncio.sleep(10)
        print(f"[{now_ms()/1000:7.1f}] istemci={STATS['clients']} ws_mesaj/10s={STATS['sent']-last} "
              f"poll_toplam={STATS['polls']}")
        last = STATS["sent"]


async def on_start(app):
    app["stats"] = asyncio.create_task(stats_loop())


def main():
    global ARGS
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8080)
    p.add_argument("--battery", action="store_true", help="battery/charging alanlarını yayınla")
    ARGS = p.parse_args()
    app = web.Application()
    app.add_routes([web.post("/api/session", session), web.get("/api/state", get_state),
                    web.post("/api/heartbeat", heartbeat), web.get("/ws", ws_handler)])
    app.on_startup.append(on_start)
    web.run_app(app, host="0.0.0.0", port=ARGS.port)


if __name__ == "__main__":
    main()
