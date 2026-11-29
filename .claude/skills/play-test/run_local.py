# Run the backend on 127.0.0.1:8765 with an in-memory Redis (fakeredis).
# Usage: python run_local.py <repo>/backend
import sys

import fakeredis
import uvicorn

sys.path.insert(0, sys.argv[1])
from redis_client import redis_client  # noqa: E402

redis_client._client = fakeredis.FakeRedis(decode_responses=True)
import main  # noqa: E402

uvicorn.run(main.app, host="127.0.0.1", port=8765, log_level="warning")
