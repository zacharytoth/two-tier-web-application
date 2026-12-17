import os
import time
import socket
import math
from concurrent.futures import ThreadPoolExecutor
from flask import Flask, jsonify, request
import requests

app = Flask(__name__)

APP_VERSION = "2.0"


@app.route("/api/message")
def get_message():
    return jsonify({
        "message": "Hello world from python!:-) VERSION 2.0",
        "application": "Kubernetes homework"
    })


@app.route("/api/info")
def get_info():
    return jsonify({
        "hostname": socket.gethostname(),
        "version": APP_VERSION
    })


def calculate_prime_numbers(n: int):
    if n < 2:
        return False
    for i in range(2, math.isqrt(n) + 1):
        if n % i == 0:
            return False
    return True


@app.route("/api/compute")
def compute():
    try:
        seconds = float(request.args.get("seconds", 5))
    except ValueError:
        seconds = 5.0
    seconds = max(0.1, min(seconds, 15.0))

    start_time = time.time()
    end_time = start_time + seconds

    count = 0
    num = 2
    while time.time() < end_time:
        if calculate_prime_numbers(num):
            count += 1
        num += 1

    elapsed = round(time.time() - start_time, 2)
    return jsonify({
        "hostname": socket.gethostname(),
        "execution_time": elapsed,
        "calculation": "prime numbers",
        "result": count
    })


@app.route("/health")
def health():
    return jsonify({"status": "healthy"}), 200


def send_compute_request(url: str, duration: float):
    try:
        resp = requests.get(
            f"{url}/api/compute",
            params={"seconds": duration},
            timeout=duration + 10
        )
        print(f"[OK] {resp.status_code} - {resp.text.strip()}", flush=True)
    except Exception as e:
        print(f"[ERROR] Request failed: {e}", flush=True)


def run_load_generator():
    backend_url = os.getenv("BACKEND_URL", "http://python-backend:5000").rstrip("/")
    request_interval = float(os.getenv("REQUEST_INTERVAL", "1"))
    compute_duration = float(os.getenv("COMPUTE_DURATION", "5"))
    concurrent_requests = int(os.getenv("CONCURRENT_REQUESTS", "3"))

    print(
        f"Starting load generator -> target={backend_url}, "
        f"interval={request_interval}s, duration={compute_duration}s, "
        f"concurrency={concurrent_requests}",
        flush=True
    )

    while True:
        with ThreadPoolExecutor(max_workers=concurrent_requests) as executor:
            futures = [
                executor.submit(send_compute_request, backend_url, compute_duration)
                for _ in range(concurrent_requests)
            ]
            for f in futures:
                f.result()

        time.sleep(request_interval)


if __name__ == "__main__":
    mode = os.getenv("APP_MODE", "server").lower()
    if mode == "server":
        print(f"Starting up the Python backend server (version: {APP_VERSION})...", flush=True)
        app.run(host="0.0.0.0", port=5000, threaded=True)
    elif mode == "load-generator":
        run_load_generator()
    else:
        raise ValueError(f"Not supported APP_MODE: {mode}")