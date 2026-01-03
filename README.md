🧳 Multi-Agent Travel Assistant (GenAI + AWS)

A production-scale, multi-agentic Travel Assistant built using Amazon Bedrock, AWS serverless services, and event-driven architecture.
The system collaboratively plans a 3–5 day trip by orchestrating multiple specialized AI agents in parallel.

🚀 Features

🤖 Multi-agent GenAI system using Amazon Bedrock

⚡ Parallel agent execution (async & event-driven)

📣 Event-driven architecture using EventBridge

🧠 Persistent conversational memory

⚡ Low-latency responses using Redis caching

📊 Analytics-ready data pipeline

☁️ Fully serverless & production-oriented

🧠 AI Agents

Each agent is responsible for a specific domain and consumes data from trusted external APIs.

Agent	Responsibility
✈️ Flight Agent	Find & book flights
🏨 Hotel Agent	Recommend & book hotels
🌦️ Weather Agent	Weather prediction
🗺️ Travel Agent	Places, restaurants & itinerary
🧩 Orchestrator	Coordinates all agents
🏗️ High-Level Architecture
User
 ↓
Streamlit / FastAPI (Chat UI)
 ↓
Orchestrator Agent
 ↓
┌────────── Parallel Execution ──────────┐
│ Flight | Hotel | Weather | Travel Agent │
└────────────────────────────────────────┘
 ↓
Lambda Functions (API & Logic)
 ↓
ElastiCache (Redis)
 ↓
DynamoDB (Persistence)
 ↓
S3 + Athena (Analytics)

🧩 Tech Stack
Frontend

Streamlit / FastAPI – Chat-based UI

GenAI

Amazon Bedrock Agents

Backend & Orchestration

AWS Lambda – Core logic & API integrations

Amazon EventBridge – Event-driven fan-out

Async execution using asyncio / aioboto3

Data Layer

ElastiCache (Redis) – Caching

DynamoDB – Persistent chat & agent state

S3 + Athena – Historical analytics

Networking & Security

VPC, Security Groups

NAT Gateway

VPC Endpoints

⚙️ Parallel Execution Strategies

Multiple orchestration patterns were explored and implemented.

✅ Approach 1: Async Lambda (Implemented)

Uses asyncio / aioboto3

Fast, simple parallelism

⏳ Approach 2: Step Functions (Planned)

Parallel state orchestration

Blocked due to missing Bedrock Agent SDK support

✅ Approach 3: Event-Driven (Implemented)
Lambda (Publisher)
 ↓
EventBridge (Pub/Sub)
 ↓
Individual Agent Lambdas

🔍 Approach 4: App Server Concurrency (Possible)

concurrent.ThreadPoolExecutor in FastAPI

🏛️ Architecture Patterns
Plan 1 – Sequential
UI → Orchestrator → Agents → Lambda → Cache → DB → Analytics

Plan 2 – Parallel (App Server)
UI → Agents → ThreadPoolExecutor → Cache → DB → Analytics

Plan 3 – Parallel (Async Lambda)
UI → Agents → Async Lambda → Cache → DB → Analytics

Plan 4 – Parallel (EventBridge) ✅
UI → Agents → Lambda → EventBridge → Agent Lambdas
                          ↓
                    Cache → DB → Analytics


<img width="1024" height="1024" alt="Event_Architecture" src="https://github.com/user-attachments/assets/5e3a8ca9-bfa3-42df-9a0b-6a2f46d9fd10" />



📊 Data & Analytics

Chat context stored in DynamoDB

Agent responses & metadata archived in S3

Athena used for querying historical interactions

Enables:

User behavior analysis

Agent performance metrics

Cost & latency insights

🧪 Current Status
Feature	Status
Parallel agent execution	✅ Implemented
Redis caching	✅ Implemented
Event-driven responses	✅ Implemented
Persistent chat storage	✅ Implemented
Step Functions orchestration	⏳ Pending
🛣️ Future Enhancements

Step Functions–based orchestration (once SDK support is available)

Agent confidence scoring

Cost-aware agent routing

Observability dashboards (CloudWatch / OpenTelemetry)

Multi-region deployment

📌 Key Takeaways

Event-driven design scales multi-agent systems effectively

Redis caching significantly reduces latency

Serverless architectures simplify GenAI production workloads

Amazon Bedrock Agents are powerful but orchestration tooling is evolving

🤝 Contributing

Contributions, suggestions, and architecture discussions are welcome!
Feel free to open an issue or submit a PR.
Connect- www.linkedin.com/in/subhra-ojha-3685a14b
