import boto3
import json
import asyncio
import aioboto3
import os

async def invoke_agent_async(session, agent_id, agent_alias_id, session_id, input_text):
    """Async agent invocation"""
    async with aioboto3.Session().client('bedrock-agent-runtime') as client:
        print(f"Invoking agent: {agent_id}")
        try:
            response = await client.invoke_agent(
                agentId=agent_id,
                agentAliasId=agent_alias_id,
                sessionId=session_id,
                inputText=input_text
            )
            result = ""
            async for event in response['completion']:
                if 'chunk' in event:
                    chunk = event['chunk']
                    if 'bytes' in chunk:
                        result += chunk['bytes'].decode('utf-8')
            
            return {'agent_id': agent_id, 'result': result, 'success': True}
        except Exception as e:
            return {'agent_id': agent_id, 'error': str(e), 'success': False}

async def run_agents_async(user_query, session_id):
    """Run multiple agents concurrently using asyncio"""
    async with aioboto3.Session().client('bedrock-agent-runtime') as session:
        print("Running agents concurrently")
        flight_agent_id=os.environ['flight_agent_id']
        travel_agent_id=os.environ['travel_agent_id']
        FLIGHT_ALIAS_ID=os.environ['FLIGHT_ALIAS_ID']
        TRAVEL_ALIAS_ID=os.environ['TRAVEL_ALIAS_ID']
        tasks = [
            invoke_agent_async(
                session,
                flight_agent_id,
                FLIGHT_ALIAS_ID,
                f"{session_id}-flight",
                f"Find flights: {user_query}"
            ),
            invoke_agent_async(
                session,
                travel_agent_id,
                TRAVEL_ALIAS_ID,
                f"{session_id}-places",
                f"Find places: {user_query}"
            )
            
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        return results

# Lambda handler
def lambda_handler(event, context):
    user_query = event['query']
    session_id = event['sessionId']

    print(f"Received query: {user_query}")
    print(f"Session ID: {session_id}")
    
    # loop = asyncio.get_event_loop()
    # results = loop.run_until_complete(run_agents_async(user_query, session_id))

    results = asyncio.run(run_agents_async(user_query, session_id))
    print(f"Results: {results}")
    
    return {
        'statusCode': 200,
        'body': json.dumps(results)
    }