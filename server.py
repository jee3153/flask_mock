from os import environ

import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, request
from markupsafe import escape

load_dotenv()


app = Flask(__name__)


# @app.route("/")
# def hello_world():
#     return "<p>Hello, World!</p>"


# @app.route("/hello")
# def hello():
#     name = request.args.get("name", "Flask")
#     return f"Hello, {escape(name)}"


@app.route("/health")
def health():
    print("request to /health..")
    return {"ok": True}


@app.route("/echo", methods=["POST"])
def echo():
    print("request to /echo..")
    data = request.get_json()

    if not data:
        return {"error": "invalid_json"}, 400
    return jsonify(data), 200


@app.route("/external")
def external():
    print("request to /external..")
    query = request.args.get("query", "Flask")
    api_key = environ.get("API_KEY")
    if not api_key:
        return jsonify({"message": "missing_api_key"}), 500
    try:
        res = requests.get(
            f"https://api.thecatapi.com/v1/images/search?limit=10&breed_ids={query}",
            headers={"x-api-key": api_key},
            timeout=10,
        )
    except requests.Timeout:
        return jsonify({"message": "request_timeout"}), 504
    except requests.RequestException:
        return jsonify({"message": "request was not successful"}), 502

    if res.status_code == 401:
        return (
            jsonify({"message": f"unauthorised access to request with query {query}"}),
            401,
        )

    # why 249 -> 503 to return? your client didn't do anything invalid; your service is temporarily unable to fetch results due to dependency limits.
    # so 503 communicates "retry later", and you can still forward "Retry-After"
    if res.status_code == 429:
        try_after = res.headers.get("Retry-After")
        body = {"error": "rate_limited", "query": query}
        headers = {"Retry-After": try_after} if try_after else {}
        return jsonify(body), 503, headers
        # return (
        #     jsonify(
        #         {
        #             "message": f"too many request has been made. try after {after_duration}"
        #         }
        #     ),
        #     429,
        #     {"Retry-After": try_after},
        # )
    if res.status_code != 200:
        return jsonify({"error": "upstream_error"}), 502

    try:
        data = res.json()
    except ValueError:
        return jsonify({"message": "decoding to json failed."}), 502

    return jsonify({"query": query, "count": len(data), "results": data}), 200
