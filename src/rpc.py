import json
import sys
import uuid
from typing import Any, Dict, Optional


class RpcClient:
    def __init__(self):
        self._call_counter = 0

    def call_world(self, tool_name: str, arguments: Dict[str, Any], idempotency_key: Optional[str] = None) -> Any:
        self._call_counter += 1
        req_id = f"call-{self._call_counter}-{uuid.uuid4().hex[:8]}"
        if idempotency_key is None:
            idempotency_key = f"idemp-{req_id}"

        msg = {
            "id": req_id,
            "method": "world.call",
            "params": {
                "tool_name": tool_name,
                "arguments": arguments,
                "idempotency_key": idempotency_key,
            },
        }
        sys.stdout.write(json.dumps(msg) + "\n")
        sys.stdout.flush()

        line = sys.stdin.readline()
        if not line:
            raise ConnectionError("EOF received while awaiting world.call response")
        resp = json.loads(line.strip())
        if "error" in resp and resp["error"]:
            raise RuntimeError(f"world.call error: {resp['error']}")
        return resp.get("result")
