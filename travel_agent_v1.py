# travel_agent.py
import json
import boto3
import os
import time


ddb = boto3.resource("dynamodb").Table("AgentResults")
bedrock = boto3.client("bedrock-agent-runtime")
eventbridge = boto3.client("events")

AGENT_ID = os.environ.get("travel_agent_id")
ALIAS_ID = os.environ.get("TRAVEL_ALIAS_ID")

# def extract_agent_text(response):
#     """
#     Safely extracts text from Bedrock Agent invoke response.
#     Handles streaming and non-streaming formats.
#     """
#     try:
#         completion = response.get("completion")
#         if not completion:
#             return ""

#         body = completion.get("body")
#         if not body:
#             return ""

#         return body.read().decode("utf-8")

#     except Exception as e:
#         print(f"[WARN] Failed to extract agent text: {e}")
#         return ""

def extract_agent_text(response):
    """
    Extract text from Bedrock Agent invoke response (EventStream).
    """
    result = ""
    print("Inside extract_agent_text")

    completion = response.get("completion")
    if not completion:
        return result

    for event in completion:
        if "chunk" in event:
            chunk = event["chunk"]
            print(f"[INFO] chunk: {chunk}")
            if "bytes" in chunk:
                result += chunk["bytes"].decode("utf-8")
            
    print(f"[INFO] Inside extract Agent result: {result}")

    return result



def lambda_handler(event, context):
    detail = event["detail"]
    session_id = detail["sessionId"]

    print(f"[INFO] Travel agent invoked with detail: {detail}")

    try:
        response = bedrock.invoke_agent(
            agentId=AGENT_ID,
            agentAliasId=ALIAS_ID,
            sessionId=session_id,
            inputText=detail["inputText"]
        )

        print(f"[INFO] Agent response: {response}")

        print(response.get("completion"))

        result_text = extract_agent_text(response)



        print(f"[INFO] Agent result text: {result_text}")


    except Exception as e:
        print(f"[ERROR] Failed to invoke agent: {e}")
        result_text = "Sorry, I was unable to find a flight for you. Please try again later."

    try:
        ddb.put_item(
            Item={
                "PK": f"SESSION#{session_id}",
                "SK": "AGENT#travel",
                "status": "COMPLETED",
                "result": result_text,
                "sessionId": session_id,
                "timestamp":int(time.time())
            }
        )
        print(f"[INFO] Saved agent result in dynamoDB")
    except Exception as e:
        print(f"[ERROR] Failed to save agent result in dynamoDB: {e}")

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
        
        print(f"[INFO] Sent event to eventbridge")
    except Exception as e:
        print(f"[ERROR] Failed to send event to eventbridge: {e}")
