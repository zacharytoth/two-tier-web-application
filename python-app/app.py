import os
import time
import socket
import math
from concurrent.futures import ThreadPoolExecutor
from flask import Flask, jsonify, request
import requests

app = Flask(__name__)

APP_VERSION = "1.0"

@app.route("/api/message")
def get_message():
        return jsonify({
                "message": "Hello world from python!:-)",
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
        for i in range(2, math.isqrt(n)+1)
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
                num +=1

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