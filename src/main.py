import json
import sys
from src.config import DEFAULT_POLICY
from src.rpc import RpcClient
from src.dispatcher import EventDispatcher


def main():
    rpc = RpcClient()
    dispatcher = EventDispatcher(DEFAULT_POLICY, rpc)

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue

        req_id = req.get("id")
        method = req.get("method")
        params = req.get("params", {})

        if method == "health":
            response = {"id": req_id, "result": {"ok": True}}
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()
        elif method == "deliver":
            kind = params.get("kind", "")
            virtual_now = params.get("virtual_now", "")
            payload = params.get("payload", {})
            try:
                res = dispatcher.dispatch(kind, virtual_now, payload)
                response = {"id": req_id, "result": res}
            except Exception as e:
                response = {"id": req_id, "result": {"status": "rejected", "summary": str(e)}}
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()
        else:
            response = {"id": req_id, "error": {"code": -32601, "message": f"Method '{method}' not found"}}
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
