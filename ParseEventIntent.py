# intent_parser.py
import json
import uuid
import boto3

eventbridge = boto3.client("events")

FLIGHT_KEYWORDS = ["flight", "fly", "airline"]
TRAVEL_KEYWORDS = ["travel", "visit", "places"]

def lambda_handler(event, context):
    user_input = event["userInput"]
    session_id = event.get("sessionId", str(uuid.uuid4()))

    text = user_input.lower()
    agents = []

    if any(k in text for k in FLIGHT_KEYWORDS):
        agents.append("flight")

    if any(k in text for k in TRAVEL_KEYWORDS):
        agents.append("travel")

    for agent in agents:
        eventbridge.put_events(
            Entries=[{
                "Source": "app.intent",
                "DetailType": "InvokeAgent",
                "Detail": json.dumps({
                    "sessionId": session_id,
                    "agentType": agent,
                    "inputText": user_input
                })
            }]
        )

    return {
        "sessionId": session_id,
        "invokedAgents": agents
    }
