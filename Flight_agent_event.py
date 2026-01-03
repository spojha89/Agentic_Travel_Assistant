# flight_agent.py
import json
import os
import time
import asyncio
import boto3
import aioboto3

# ---------- AWS Clients (sync-safe ones) ----------
ddb = boto3.resource("dynamodb").Table("AgentResults")
eventbridge = boto3.client("events")

# ---------- ENV ----------
AGENT_ID = os.environ["flight_agent_id"]
ALIAS_ID = os.environ["FLIGHT_ALIAS_ID"]

# ---------- ASYNC: Bedrock Agent Invocation ----------
async def invoke_flight_agent(session_id: str, input_text: str) -> str:
    """
    Invokes Bedrock Agent asynchronously and consumes EventStream correctly.
    """

    result = ""

    session = aioboto3.Session()

    async with session.client("bedrock-agent-runtime") as bedrock:
        response = await bedrock.invoke_agent(
            agentId=AGENT_ID,
            agentAliasId=ALIAS_ID,
            sessionId=session_id,
            inputText=input_text
        )

        completion = response.get("completion")
        print(f"[INFO] Completion: {completion}")
        
        if not completion:
            print("[WARN] No completion returned from agent")
            return result

        # ✅ Correct way to consume EventStream
        async for event in completion:
            # The event structure from Bedrock Agents
            print(f"[DEBUG] Received event: {event.keys()}")
            
            # Handle chunk events (contains the actual response text)
            if "chunk" in event:
                chunk_data = event["chunk"]
                
                # Check for bytes in the chunk
                if "bytes" in chunk_data:
                    decoded_text = chunk_data["bytes"].decode("utf-8")
                    result += decoded_text
                    print(f"[DEBUG] Chunk bytes: {decoded_text}")
                
                # Some responses may have attribution directly in chunk
                if "attribution" in chunk_data:
                    print(f"[DEBUG] Attribution: {chunk_data['attribution']}")

            # Handle trace events (for debugging)
            elif "trace" in event:
                trace_data = event["trace"]
                print(f"[TRACE] {json.dumps(trace_data, default=str)}")
            
            # Handle internal server exceptions
            elif "internalServerException" in event:
                error_msg = event["internalServerException"]
                print(f"[ERROR] Internal server exception: {error_msg}")
                raise Exception(f"Bedrock agent error: {error_msg}")
            
            # Handle validation exceptions
            elif "validationException" in event:
                error_msg = event["validationException"]
                print(f"[ERROR] Validation exception: {error_msg}")
                raise Exception(f"Validation error: {error_msg}")
            
            # Handle other event types
            else:
                print(f"[DEBUG] Unhandled event type: {list(event.keys())}")

    return result.strip()

# ---------- SYNC LAMBDA ENTRYPOINT ----------
def lambda_handler(event, context):
    detail = event["detail"]
    session_id = detail["sessionId"]
    user_input = detail["inputText"]

    print(f"[INFO] Flight agent invoked: {detail}")
    print(f"[INFO] User input: {user_input}")

    try:
        # ✅ Bridge async → sync
        result_text = asyncio.run(
            invoke_flight_agent(session_id, user_input)
        )

        if not result_text:
            raise ValueError("Empty agent response")

        print(f"[INFO] Flight agent result: {result_text}")

    except Exception as e:
        print(f"[ERROR] Flight agent invocation failed: {e}")
        result_text = (
            "Sorry, I was unable to find a flight for you. "
            "Please try again later."
        )

    # ---------- Persist result ----------
    try:
        ddb.put_item(
            Item={
                "PK": f"SESSION#{session_id}",
                "SK": "AGENT#flight",
                "status": "COMPLETED",
                "result": result_text,
                "sessionId": session_id,
                "timestamp": int(time.time())
            }
        )
        print("[INFO] Flight agent result saved to DynamoDB")

    except Exception as e:
        print(f"[ERROR] DynamoDB write failed: {e}")

    # ---------- Notify collector ----------
    try:
        eventbridge.put_events(
            Entries=[{
                "Source": "app.agent",
                "DetailType": "AgentCompleted",
                "Detail": json.dumps({
                    "sessionId": session_id,
                    "agent": "flight"
                })
            }]
        )
        print("[INFO] EventBridge notification sent")

    except Exception as e:
        print(f"[ERROR] EventBridge failed: {e}")

    return {
        "statusCode": 200,
        "body": json.dumps({
            "sessionId": session_id,
            "result": result_text
        })
    }