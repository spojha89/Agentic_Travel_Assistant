import json
import boto3
import os
import time
import redis

# AWS clients
ddb = boto3.resource("dynamodb").Table("AgentResults")
bedrock = boto3.client("bedrock-agent-runtime")
eventbridge = boto3.client("events")

# Agent config
AGENT_ID = os.environ.get("travel_agent_id")
ALIAS_ID = os.environ.get("TRAVEL_ALIAS_ID")

# Redis config (Redis or Valkey compatible)
REDIS_HOST = os.environ.get("REDIS_HOST")
REDIS_PORT = int(os.environ.get("REDIS_PORT", "6379"))

redis_client = None
if REDIS_HOST:
    try:
        redis_client = redis.Redis(
            host=REDIS_HOST,
            port=REDIS_PORT,
            ssl=True,
            ssl_cert_reqs="none",
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5
        )
        redis_client.ping()
        print("[INFO] Connected to Redis")
    except Exception as e:
        print(f"[WARN] Redis unavailable: {e}")
        redis_client = None


def extract_agent_text(response):
    """
    Extract text from Bedrock Agent invoke response (EventStream).
    """
    result = ""

    completion = response.get("completion")
    if not completion:
        return result

    for event in completion:
        if "chunk" in event and "bytes" in event["chunk"]:
            result += event["chunk"]["bytes"].decode("utf-8")

    return result


def lambda_handler(event, context):
    detail = event["detail"]
    session_id = detail["sessionId"]
    input_text = detail["inputText"]

    print(f"[INFO] Travel agent invoked for session {session_id}")

    cache_key = f"session:{session_id}:travel"
    lock_key = f"lock:session:{session_id}:travel"

    # 1️⃣ Try Redis cache
    if redis_client:
        try:
            print("[INFO] Checking cache")
            cached = redis_client.get(cache_key)
            if cached:
                print("[INFO] Cache hit – skipping Bedrock call")
                result_text = cached
                return finalize(session_id, result_text)
        except Exception as e:
            print(f"[WARN] Redis read failed: {e}")

    # 2️⃣ Acquire execution lock (prevents duplicate agent runs)
    if redis_client:
        try:
            print("[INFO] Acquiring execution lock")
            acquired = redis_client.set(lock_key, "1", nx=True, ex=60)
            if not acquired:
                print("[INFO] Agent already running for this session")
                return
        except Exception as e:
            print(f"[WARN] Redis lock failed: {e}")

    # 3️⃣ Invoke Bedrock Agent
    try:
        print("[INFO] Calling Bedrock Agent")
        response = bedrock.invoke_agent(
            agentId=AGENT_ID,
            agentAliasId=ALIAS_ID,
            sessionId=session_id,
            inputText=input_text
        )

        result_text = extract_agent_text(response)
        print("[INFO] Agent response generated")

        # Cache result (10 minutes)
        if redis_client:
            try:
                print("[INFO] Caching actual result")
                redis_client.setex(cache_key, 600, result_text)
            except Exception as e:
                print(f"[WARN] Redis write failed: {e}")

    except Exception as e:
        print(f"[ERROR] Bedrock invocation failed: {e}")
        result_text = "Sorry, I was unable to find travel information at this time."

    return finalize(session_id, result_text)


def finalize(session_id, result_text):
    """
    Persist result and notify downstream agents.
    """
    # Save to DynamoDB
    try:
        ddb.put_item(
            Item={
                "PK": f"SESSION#{session_id}",
                "SK": "AGENT#travel",
                "status": "COMPLETED",
                "result": result_text,
                "sessionId": session_id,
                "timestamp": int(time.time())
            }
        )
        print("[INFO] Saved result to DynamoDB")
    except Exception as e:
        print(f"[ERROR] DynamoDB write failed: {e}")

    # Emit EventBridge event
    try:
        eventbridge.put_events(
            Entries=[{
                "Source": "app.agent",
                "DetailType": "AgentCompleted",
                "Detail": json.dumps({
                    "sessionId": session_id,
                    "agent": "travel"
                })
            }]
        )
        print("[INFO] Event sent to EventBridge")
    except Exception as e:
        print(f"[ERROR] EventBridge failed: {e}")

    return {
        "statusCode": 200,
        "body": result_text
    }
