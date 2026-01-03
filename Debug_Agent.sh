#!/bin/bash

# Complete Bedrock-Lambda Connection Fix Script
# This script diagnoses and fixes the connection between Bedrock Agent and Lambda

set -e

LAMBDA_NAME="FlightAgent"
AGENT_ID="FOQZP5M9E0"
ACCOUNT_ID="848820662735"
REGION="us-east-1"

echo "=========================================="
echo "Bedrock-Lambda Connection Diagnostic & Fix"
echo "=========================================="

# Step 1: Check if Lambda exists
echo -e "\n[1/8] Checking Lambda function exists..."
if aws lambda get-function --function-name $LAMBDA_NAME --region $REGION &>/dev/null; then
    echo "✅ Lambda function exists"
else
    echo "❌ Lambda function not found!"
    exit 1
fi

# Step 2: Get Lambda ARN
echo -e "\n[2/8] Getting Lambda ARN..."
LAMBDA_ARN=$(aws lambda get-function-configuration \
    --function-name $LAMBDA_NAME \
    --region $REGION \
    --query 'FunctionArn' \
    --output text)
echo "Lambda ARN: $LAMBDA_ARN"

# Step 3: Check Lambda resource policy
echo -e "\n[3/8] Checking Lambda resource policy..."
if aws lambda get-policy --function-name $LAMBDA_NAME --region $REGION &>/dev/null; then
    echo "✅ Lambda has a resource policy"
    aws lambda get-policy --function-name $LAMBDA_NAME --region $REGION | jq -r '.Policy' | jq .
else
    echo "⚠️  Lambda has no resource policy - will add"
fi

# Step 4: Remove old permission if exists
echo -e "\n[4/8] Removing old permissions (if any)..."
aws lambda remove-permission \
    --function-name $LAMBDA_NAME \
    --statement-id bedrock-agent-invoke \
    --region $REGION 2>/dev/null || echo "No old permission to remove"

aws lambda remove-permission \
    --function-name $LAMBDA_NAME \
    --statement-id bedrock-agent-invoke-v2 \
    --region $REGION 2>/dev/null || echo "No old permission v2 to remove"

aws lambda remove-permission \
    --function-name $LAMBDA_NAME \
    --statement-id bedrock-agent-invoke-full \
    --region $REGION 2>/dev/null || echo "No old permission full to remove"

# Step 5: Add correct permission
echo -e "\n[5/8] Adding Bedrock invoke permission..."
aws lambda add-permission \
    --function-name $LAMBDA_NAME \
    --statement-id bedrock-agent-invoke-correct \
    --action lambda:InvokeFunction \
    --principal bedrock.amazonaws.com \
    --source-arn "arn:aws:bedrock:${REGION}:${ACCOUNT_ID}:agent/${AGENT_ID}" \
    --region $REGION

echo "✅ Permission added"

# Step 6: Verify permission was added
echo -e "\n[6/8] Verifying permission..."
sleep 2
POLICY=$(aws lambda get-policy --function-name $LAMBDA_NAME --region $REGION --query 'Policy' --output text)
echo "$POLICY" | jq .

if echo "$POLICY" | grep -q "bedrock.amazonaws.com"; then
    echo "✅ Bedrock permission verified"
else
    echo "❌ Bedrock permission not found in policy!"
fi

# Step 7: Check Bedrock Agent configuration
echo -e "\n[7/8] Checking Bedrock Agent configuration..."

# Get agent details
echo "Getting agent details..."
AGENT_STATUS=$(aws bedrock-agent get-agent \
    --agent-id $AGENT_ID \
    --region $REGION \
    --query 'agent.agentStatus' \
    --output text)
echo "Agent Status: $AGENT_STATUS"

# Get action groups
echo -e "\nListing action groups..."
ACTION_GROUPS=$(aws bedrock-agent list-agent-action-groups \
    --agent-id $AGENT_ID \
    --agent-version DRAFT \
    --region $REGION)
echo "$ACTION_GROUPS" | jq .

# Get first action group ID
ACTION_GROUP_ID=$(echo "$ACTION_GROUPS" | jq -r '.actionGroupSummaries[0].actionGroupId')
echo -e "\nAction Group ID: $ACTION_GROUP_ID"

if [ "$ACTION_GROUP_ID" != "null" ] && [ ! -z "$ACTION_GROUP_ID" ]; then
    echo -e "\nGetting action group details..."
    ACTION_GROUP_DETAILS=$(aws bedrock-agent get-agent-action-group \
        --agent-id $AGENT_ID \
        --agent-version DRAFT \
        --action-group-id $ACTION_GROUP_ID \
        --region $REGION)
    
    echo "$ACTION_GROUP_DETAILS" | jq .
    
    # Check if Lambda is configured
    AG_LAMBDA=$(echo "$ACTION_GROUP_DETAILS" | jq -r '.agentActionGroup.actionGroupExecutor.lambda')
    echo -e "\nAction Group Lambda ARN: $AG_LAMBDA"
    
    if [ "$AG_LAMBDA" == "$LAMBDA_ARN" ]; then
        echo "✅ Action Group Lambda ARN matches"
    else
        echo "⚠️  Action Group Lambda ARN mismatch!"
        echo "Expected: $LAMBDA_ARN"
        echo "Found: $AG_LAMBDA"
    fi
else
    echo "⚠️  No action groups found"
fi

# Step 8: Check Bedrock Agent Role permissions
echo -e "\n[8/8] Checking Bedrock Agent Role permissions..."
AGENT_ROLE_ARN=$(aws bedrock-agent get-agent \
    --agent-id $AGENT_ID \
    --region $REGION \
    --query 'agent.agentResourceRoleArn' \
    --output text)
echo "Agent Role ARN: $AGENT_ROLE_ARN"

AGENT_ROLE_NAME=$(echo $AGENT_ROLE_ARN | awk -F'/' '{print $NF}')
echo "Agent Role Name: $AGENT_ROLE_NAME"

echo -e "\nChecking role policies..."
echo "Attached policies:"
aws iam list-attached-role-policies --role-name $AGENT_ROLE_NAME

echo -e "\nInline policies:"
INLINE_POLICIES=$(aws iam list-role-policies --role-name $AGENT_ROLE_NAME --query 'PolicyNames' --output text)
if [ ! -z "$INLINE_POLICIES" ]; then
    for policy in $INLINE_POLICIES; do
        echo "Policy: $policy"
        aws iam get-role-policy --role-name $AGENT_ROLE_NAME --policy-name $policy | jq -r '.PolicyDocument'
    done
else
    echo "No inline policies"
fi

# Check if role has Lambda invoke permission
echo -e "\nChecking if role can invoke Lambda..."
ROLE_CAN_INVOKE=false

# Check inline policies
for policy in $INLINE_POLICIES; do
    POLICY_DOC=$(aws iam get-role-policy --role-name $AGENT_ROLE_NAME --policy-name $policy --query 'PolicyDocument' --output text)
    if echo "$POLICY_DOC" | grep -q "lambda:InvokeFunction"; then
        ROLE_CAN_INVOKE=true
        echo "✅ Found Lambda invoke permission in inline policy: $policy"
        break
    fi
done

if [ "$ROLE_CAN_INVOKE" = false ]; then
    echo "⚠️  Agent role does NOT have Lambda invoke permission"
    echo "Adding Lambda invoke permission to agent role..."
    
    cat > /tmp/lambda-invoke-policy.json << EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "lambda:InvokeFunction",
      "Resource": "$LAMBDA_ARN"
    }
  ]
}
EOF
    
    aws iam put-role-policy \
        --role-name $AGENT_ROLE_NAME \
        --policy-name BedrockAgentLambdaInvokePolicy \
        --policy-document file:///tmp/lambda-invoke-policy.json
    
    echo "✅ Lambda invoke permission added to agent role"
    rm /tmp/lambda-invoke-policy.json
fi

# Summary
echo -e "\n=========================================="
echo "Summary"
echo "=========================================="
echo "✅ Lambda function exists: $LAMBDA_NAME"
echo "✅ Lambda ARN: $LAMBDA_ARN"
echo "✅ Bedrock invoke permission added"
echo "✅ Agent ID: $AGENT_ID"
echo "✅ Agent Status: $AGENT_STATUS"

if [ "$AGENT_STATUS" != "PREPARED" ] && [ "$AGENT_STATUS" != "VERSIONED" ]; then
    echo -e "\n⚠️  WARNING: Agent is not PREPARED!"
    echo "Run this command to prepare the agent:"
    echo "aws bedrock-agent prepare-agent --agent-id $AGENT_ID --region $REGION"
fi

echo -e "\n=========================================="
echo "Next Steps"
echo "=========================================="
echo "1. Wait 30 seconds for permissions to propagate"
echo "2. If agent status is not PREPARED, run:"
echo "   aws bedrock-agent prepare-agent --agent-id $AGENT_ID --region $REGION"
echo "3. Test in Bedrock console with: 'Find flights from NYC to CHI'"
echo "4. Check Lambda logs:"
echo "   aws logs tail /aws/lambda/$LAMBDA_NAME --follow"
echo ""
echo "If still not working, run this test:"
echo "aws bedrock-agent-runtime invoke-agent \\"
echo "  --agent-id $AGENT_ID \\"
echo "  --agent-alias-id TSTALIASID \\"
echo "  --session-id test-\$(date +%s) \\"
echo "  --input-text 'Search for airports in New York' \\"
echo "  --enable-trace \\"
echo "  response.txt && cat response.txt"
echo "=========================================="