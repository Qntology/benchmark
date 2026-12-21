import json
import sys
import time


def main() -> None:
    for line in sys.stdin:
        if not line.strip():
            continue
        request = json.loads(line)
        cmd = request.get("cmd")
        if cmd == "fail":
            response = {"id": request["id"], "ok": False, "error": {"kind": "test", "message": "boom"}}
        elif cmd == "sleep":
            time.sleep(float(request.get("args", {}).get("seconds", 0.1)))
            response = {"id": request["id"], "ok": True, "result": {"slept": True}}
        else:
            response = {"id": request["id"], "ok": True, "result": request.get("args")}
        print(json.dumps(response), flush=True)


if __name__ == "__main__":
    main()
