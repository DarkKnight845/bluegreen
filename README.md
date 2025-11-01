# DevOps Stage 3: Observability & Alerts for Blue/Green Deployment

## 📋 Overview

This project implements comprehensive observability and alerting for a Blue/Green deployment architecture. It extends Stage 2 by adding:

- **Custom Nginx logging** with pool, release, and upstream details
- **Real-time log monitoring** with a Python watcher service
- **Slack alerts** for failover events and high error rates
- **Configurable thresholds** and alert cooldowns
- **Maintenance mode** to suppress alerts during planned changes

## 🏗️ Architecture
```
┌─────────────┐
│   Client    │
└──────┬──────┘
       │
       v
┌──────────────┐     ┌─────────────────┐
│    Nginx     │────>│  Nginx Logs     │
│ Load Balancer│     │ (Shared Volume) │
└──┬────────┬──┘     └────────┬────────┘
   │        │                  │
   v        v                  v
┌─────┐  ┌─────┐      ┌───────────────┐
│ Blue│  │Green│      │ Alert Watcher │
│ Pool│  │Pool │      │   (Python)    │
└─────┘  └─────┘      └───────┬───────┘
                              │
                              v
                       ┌─────────────┐
                       │    Slack    │
                       └─────────────┘
```

## 🚀 Quick Start

### Prerequisites

- Docker & Docker Compose
- Slack workspace with webhook access
- Stage 2 setup completed (Blue/Green deployment)

### Setup

1. **Clone the repository:**
```bash
   git clone https://github.com/DarkKnight845/bluegreen.git
```

2. **Configure environment:**
```bash
   cp .env.example .env
```

3. **Create Slack webhook:**
   - Go to https://api.slack.com/messaging/webhooks
   - Create a new webhook for your workspace
   - Copy the webhook URL

4. **Update `.env` file:**
```bash
   nano .env
   # Add your Slack webhook URL
```

5. **Start the stack:**
```bash
   docker compose up -d
```

6. **Verify services:**
```bash
   docker compose ps
```

## 📖 Documentation

- [runbook.md](./runbook.md) - Operational procedures and troubleshooting

## 📝 License

This project is for educational purposes as part of the DevOps Internship Stage 3.