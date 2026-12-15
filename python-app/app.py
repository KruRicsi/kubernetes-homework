

import os
import socket
import sys
import time
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

from flask import Flask, jsonify, request



APP_VERSION = os.environ.get("APP_VERSION", "1.0")
APP_MODE = os.environ.get("APP_MODE", "server").strip().lower()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
log = logging.getLogger("python-app")

def get_hostname() -> str:
    """Resolve the container hostname dynamically (the Pod name in k8s)."""
    return os.environ.get("HOSTNAME") or socket.gethostname()



MAX_COMPUTE_SECONDS = 15.0

def is_prime(n: int) -> bool:
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    i = 3
    while i * i <= n:
        if n % i == 0:
            return False
        i += 2
    return True

def count_primes_for(duration: float):
   
    duration = max(0.0, min(duration, MAX_COMPUTE_SECONDS))
    start = time.perf_counter()
    candidate = 2
    primes_found = 0
    while True:
        for _ in range(500):
            if is_prime(candidate):
                primes_found += 1
            candidate += 1
        if time.perf_counter() - start >= duration:
            break
    elapsed = time.perf_counter() - start
    return primes_found, elapsed


app = Flask(__name__)

@app.route("/api/message")
def api_message():
    return jsonify(
        {
            "message": "Hello from Python!",
            "application": "Kubernetes homework",
        }
    )

@app.route("/api/info")
def api_info():
    return jsonify(
        {
            "hostname": get_hostname(),
            "version": APP_VERSION,
        }
    )

@app.route("/api/compute")
def api_compute():
    try:
        seconds = float(request.args.get("seconds", "5"))
    except (TypeError, ValueError):
        seconds = 5.0
    seconds = max(0.0, min(seconds, MAX_COMPUTE_SECONDS))

    result, elapsed = count_primes_for(seconds)

    return jsonify(
        {
            "hostname": get_hostname(),
            "execution_time": round(elapsed, 2),
            "calculation": "prime numbers",
            "result": result,
        }
    )

@app.route("/health")
def health():
    return jsonify({"status": "ok"}), 200


def run_load_generator() -> None:
    backend_url = os.environ.get("BACKEND_URL", "http://python-backend:PORT").rstrip("/")
    request_interval = float(os.environ.get("REQUEST_INTERVAL", "1"))
    compute_duration = float(os.environ.get("COMPUTE_DURATION", "5"))
    concurrent_requests = int(os.environ.get("CONCURRENT_REQUESTS", "3"))

    compute_endpoint = f"{backend_url}/api/compute?seconds={compute_duration}"

    log.info(
        "Load generator starting | backend=%s interval=%ss duration=%ss concurrency=%s",
        backend_url,
        request_interval,
        compute_duration,
        concurrent_requests,
    )

    import requests

    def one_request(i: int):
        try:
            resp = requests.get(compute_endpoint, timeout=compute_duration + 10)
            resp.raise_for_status()
            data = resp.json()
            return (
                True,
                f"req#{i} ok host={data.get('hostname')} "
                f"exec={data.get('execution_time')}s result={data.get('result')}",
            )
        except Exception as exc:
            return (False, f"req#{i} FAILED: {exc}")

    batch = 0
    while True:
        batch += 1
        with ThreadPoolExecutor(max_workers=concurrent_requests) as pool:
            futures = [pool.submit(one_request, i) for i in range(concurrent_requests)]
            ok = 0
            for fut in as_completed(futures):
                success, message = fut.result()
                if success:
                    ok += 1
                    log.info(message)
                else:
                    log.warning(message)
        log.info(
            "batch #%s done | %s/%s succeeded | sleeping %ss",
            batch,
            ok,
            concurrent_requests,
            request_interval,
        )
        time.sleep(request_interval)



def main() -> None:
    if APP_MODE == "load-generator":
        run_load_generator()
    elif APP_MODE == "server":
        port = int(os.environ.get("PORT", "5000"))
        log.info("Starting Flask server on 0.0.0.0:%s (version %s)", port, APP_VERSION)
        app.run(host="0.0.0.0", port=port)
    else:
        log.error("Unknown APP_MODE=%r (expected 'server' or 'load-generator')", APP_MODE)
        sys.exit(1)

if __name__ == "__main__":
    main()