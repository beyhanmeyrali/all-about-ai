#!/usr/bin/env python3
"""Decode-speed benchmark through llama-server, for things llama-bench can't measure
(DSpark speculative decoding, the MoE expert cache).

Starts llama-server with the given extra args, sends the same three greedy chat prompts
(code, explanation, JSON) one at a time, and reports decode tok/s = total generated tokens /
total decode time, the draft acceptance rate, and peak VRAM.

Usage:
  ./inkling_server_bench.py --label "ncmoe 12" -- -m model.gguf -ngl 99 -ncmoe 12 -fa on
Results are appended to inkling_server_bench.json.
"""
import argparse, json, os, signal, subprocess, sys, threading, time, urllib.request

LLAMA_BIN = os.environ.get(
    "LLAMA_BIN",
    "/home/ubuntu/workspace/projects/all-about-ai/llm-inference/build/llama.cpp-latest/build-cuda/bin")
PORT = 8199
PROMPTS = [
    "Write a Python function that parses an ISO-8601 duration string like 'P3DT4H5M' into "
    "total seconds. Include docstring and a few test cases.",
    "Explain how a CPU cache hierarchy works and why cache misses hurt performance, "
    "for a junior developer.",
    "Return a JSON object describing three fictional books, each with title, author, year, "
    "genres (array) and a one-sentence summary. Output only the JSON.",
]
N_PREDICT = 256


def post(path, body, timeout=600):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def wait_ready(proc, timeout=600):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if proc.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(1)
    return False


def vram_used_mib():
    out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                         capture_output=True, text=True).stdout
    return int(out.strip().splitlines()[0])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                   "inkling_server_bench.json"))
    ap.add_argument("server_args", nargs=argparse.REMAINDER)
    a = ap.parse_args()
    args = [x for x in a.server_args if x != "--"]

    log = open(f"/tmp/inkling_server_{PORT}.log", "w")
    proc = subprocess.Popen([os.path.join(LLAMA_BIN, "llama-server"), *args, "--port", str(PORT),
                             "--host", "127.0.0.1", "-np", "1", "--jinja", "--no-warmup"],
                            stdout=log, stderr=subprocess.STDOUT, preexec_fn=os.setsid)
    result = {"label": a.label, "args": args}
    try:
        if not wait_ready(proc):
            result["error"] = "server failed to start (OOM?) - see " + log.name
            print(json.dumps(result)); return
        peak = [vram_used_mib()]
        stop = threading.Event()

        def sample():
            while not stop.is_set():
                peak[0] = max(peak[0], vram_used_mib()); time.sleep(0.5)
        threading.Thread(target=sample, daemon=True).start()

        # warm-up request so first-call overheads don't count
        post("/v1/chat/completions", {"messages": [{"role": "user", "content": "Hi"}],
                                      "max_tokens": 16, "temperature": 0,
                                      "chat_template_kwargs": {"reasoning_effort": "none"}})
        gen = dec_ms = pp_tok = pp_ms = drafted = accepted = 0
        for p in PROMPTS:
            r = post("/v1/chat/completions", {
                "messages": [{"role": "user", "content": p}], "max_tokens": N_PREDICT,
                "temperature": 0, "chat_template_kwargs": {"reasoning_effort": "none"}})
            t = r["timings"]
            gen += t["predicted_n"]; dec_ms += t["predicted_ms"]
            pp_tok += t["prompt_n"]; pp_ms += t["prompt_ms"]
            drafted += t.get("draft_n", 0); accepted += t.get("draft_n_accepted", 0)
        stop.set()
        result.update({
            "decode_tok_s": round(gen / dec_ms * 1000, 1),
            "prompt_tok_s": round(pp_tok / pp_ms * 1000, 1),
            "generated_tokens": gen,
            "draft_accept": f"{accepted}/{drafted}" if drafted else None,
            "draft_accept_pct": round(100 * accepted / drafted, 1) if drafted else None,
            "peak_vram_mib": peak[0],
        })
        print(json.dumps(result))
    finally:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(30)
        except ProcessLookupError:
            pass  # already exited (e.g. failed to load)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
        data = json.load(open(a.out)) if os.path.exists(a.out) else []
        data.append(result)
        json.dump(data, open(a.out, "w"), indent=2)


if __name__ == "__main__":
    sys.exit(main())
