"""Dummy policy server speaking openpi's websocket protocol, for testing the LIBERO adapter without a GPU.

It is NOT a policy: it ignores the images and returns a scripted motion from the robot state (move forward and down,
close the gripper, lift), so episodes exercise the simulator, the perturbations, contact logging, video and the trace code.
Every episode is expected to fail. Same protocol as openpi's WebsocketPolicyServer: on connect the server sends
msgpack metadata; then each message is a packed observation dict and each reply a packed {"actions": (H, 7)}.
GET /healthz returns 200.

  source env.sh && python scripts/dummy_server.py --port 8000
"""
import argparse
import asyncio
import http
import time

import numpy as np
from openpi_client import msgpack_numpy

H = 10                     # action chunk length (pi0.5-LIBERO returns 10; the client replans every 5)


def act(state):
    """Stateless scripted motion from the observed state [eef xyz, axis-angle, 2 finger joints]: with the gripper
    open, move forward and down to 1.0 m, then close; once closed, lift. Same observation -> same action, so
    episodes are reproducible and independent of what ran before on the same connection."""
    s = np.asarray(state, float)
    z, gap = s[2], s[6] - s[7]
    a = np.zeros((H, 7))
    if gap > 0.06:
        if z > 1.0:
            a[:, :3] = [0.3, 0.0, -0.5]; a[:, 6] = -1.0
        else:
            a[:, 6] = 1.0
    else:
        a[:, :3] = [0.0, 0.0, 0.5]; a[:, 6] = 1.0
    return a


async def handler(ws):
    packer = msgpack_numpy.Packer()
    await ws.send(packer.pack({"dummy": True, "warrant_seeded_noise": True}))
    while True:
        try:
            obs = msgpack_numpy.unpackb(await ws.recv())
        except Exception:
            break
        t0 = time.monotonic()
        seed = obs.pop("warrant/noise_seed", None)          # accepted and echoed, as scripts/serve_seeded.py does
        a = act(obs.get("observation/state"))
        r = {"actions": a, "server_timing": {"infer_ms": 1000 * (time.monotonic() - t0)}}
        if seed is not None:
            r["warrant/noise_seed"] = int(seed)
        await ws.send(packer.pack(r))


async def main(host, port):
    try:                                           # websockets >= 13: new asyncio API (as openpi's server)
        from websockets.asyncio.server import serve

        def health(connection, request):
            if request.path == "/healthz":
                return connection.respond(http.HTTPStatus.OK, "OK\n")
            return None
        async with serve(handler, host, port, compression=None, max_size=None, process_request=health) as srv:
            print(f"dummy policy server on {host}:{port}", flush=True)
            await srv.serve_forever()
    except ImportError:                            # legacy API
        import websockets

        async def health(path, headers):
            if path == "/healthz":
                return http.HTTPStatus.OK, [], b"OK\n"
            return None

        async def legacy(ws, path=None):
            await handler(ws)
        async with websockets.serve(legacy, host, port, compression=None, max_size=None, process_request=health):
            print(f"dummy policy server (legacy websockets) on {host}:{port}", flush=True)
            await asyncio.Future()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    a = ap.parse_args()
    asyncio.run(main(a.host, a.port))
