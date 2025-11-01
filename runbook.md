# Blue/Green Deployment Runbook

## Overview
This runbook provides guidance for responding to alerts from the Blue/Green deployment observability system. All alerts are sent to Slack and logged to the alert-watcher container.

---

## Alert Types

### 🔴 Failover Detected

**Alert Message:**
```
Failover Detected
- From: blue pool
- To: green pool
- Time: 2025-11-01 14:30:45
- Action: Check health of blue pool containers
```

**What It Means:**
- Nginx has automatically switched traffic from one pool to another
- The primary pool is experiencing health check failures or returning error responses
- The system is now serving requests from the backup pool

**Operator Actions:**

1. **Immediate (0-5 minutes):**
   - Verify the backup pool is handling traffic correctly
```bash
   # Check which pool is currently active
   curl -v http://localhost:8080/ | grep -i x-app-pool
   
   # Monitor Nginx logs
   docker compose logs -f nginx | grep pool=
```

2. **Investigation (5-30 minutes):**
   - Check the failed pool's container health
```bash
   # View container status
   docker compose ps
   
   # Check application logs for errors
   docker compose logs app-blue
   docker compose logs app-green
   
   # Review container health checks
   docker inspect <container-id> | grep -A 10 Health
```

3. **Root Cause Analysis:**
   - Review application logs for exceptions
   - Check resource utilization (CPU, memory, disk)
   - Verify database/external service connectivity
   - Look for recent deployments or configuration changes

4. **Resolution:**
   - Fix the underlying issue in the failed pool
   - Verify health checks pass
   - Manually switch back if needed:
```bash
   # Update .env file
   ACTIVE_POOL=blue  # or green
   
   # Restart Nginx to pick up changes
   docker compose restart nginx
```

---

### ⚠️ High Error Rate Detected

**Alert Message:**
```
High Error Rate Detected
- Current Rate: 5.50%
- Threshold: 2%
- Window Size: 200 requests
- Time: 2025-11-01 14:35:22
- Action: Inspect upstream logs and consider pool toggle
```

**What It Means:**
- The currently active pool is returning an elevated rate of 5xx errors
- Error rate has exceeded the configured threshold over the sliding window
- May indicate application issues, resource exhaustion, or upstream dependency failures

**Operator Actions:**

1. **Immediate (0-5 minutes):**
   - Check current error rate in real-time
```bash
   # View recent error responses
   docker compose logs nginx | grep "upstream_status=5" | tail -20
   
   # Check alert-watcher metrics
   docker compose logs alert-watcher | tail -50
```

2. **Assess Severity:**
   - Determine if errors are increasing or stabilizing
   - Check if errors affect all endpoints or specific routes
```bash
   # Filter by status code
   docker compose logs nginx | grep "upstream_status=5" | awk '{print $7}' | sort | uniq -c
```

3. **Consider Emergency Failover:**
   - If errors are critical and affecting users, manually switch pools:
```bash
   # Enable maintenance mode to suppress failover alerts
   echo "MAINTENANCE_MODE=true" >> .env
   docker compose restart alert-watcher
   
   # Switch active pool
   # Edit .env: ACTIVE_POOL=green (or blue)
   docker compose restart nginx
   
   # Disable maintenance mode
   # Edit .env: MAINTENANCE_MODE=false
   docker compose restart alert-watcher
```

4. **Investigation:**
   - Check application metrics and logs
```bash
   # View application errors
   docker compose logs app-blue | grep -i error
   docker compose logs app-green | grep -i error
```
   - Verify external dependencies (databases, APIs, cache)
   - Check resource constraints
```bash
   docker stats
```

5. **Resolution:**
   - Address root cause (fix bugs, scale resources, etc.)
   - Deploy fix to affected pool
   - Monitor error rate return to normal
   - Document incident for post-mortem

---

### ✅ Recovery Alert (Optional Enhancement)

**What It Means:**
- Previously failed pool has recovered and is serving traffic again
- System has returned to normal operations

**Operator Actions:**
- Verify stability over the next 30 minutes
- Document what caused the failure
- Update runbooks if new failure mode discovered

---

## Maintenance Procedures

### Planned Pool Toggles

When performing planned maintenance or deployments, suppress automatic alerts:
```bash
# Before starting maintenance
echo "MAINTENANCE_MODE=true" >> .env
docker compose restart alert-watcher

# Perform your changes
# ... deploy new version, toggle pools, etc.

# After maintenance complete
# Edit .env: MAINTENANCE_MODE=false
docker compose restart alert-watcher
```

### Testing Alerts

**Test Failover Alert:**
```bash
# Stop the active pool
docker compose stop app-blue  # or app-green

# Generate traffic to trigger failover
for i in {1..50}; do curl http://localhost:8080/; done

# Check Slack for alert
# Restart stopped container
docker compose start app-blue
```

**Test Error Rate Alert:**
```bash
# Manually inject errors (requires app modification or chaos testing)
# Or temporarily lower threshold
echo "ERROR_RATE_THRESHOLD=0.5" >> .env
docker compose restart alert-watcher

# Generate traffic to trigger alert
```

---

## Configuration Reference

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `ACTIVE_POOL` | `blue` | Initial active pool (blue or green) |
| `SLACK_WEBHOOK_URL` | Required | Slack incoming webhook URL |
| `ERROR_RATE_THRESHOLD` | `2` | Error rate percentage to trigger alert |
| `WINDOW_SIZE` | `200` | Number of requests in sliding window |
| `ALERT_COOLDOWN_SEC` | `300` | Seconds between duplicate alerts |
| `MAINTENANCE_MODE` | `false` | Suppress alerts during planned changes |

### Adjusting Sensitivity

**More Sensitive (catch issues faster):**
```bash
ERROR_RATE_THRESHOLD=1      # Lower threshold
WINDOW_SIZE=100             # Smaller window
ALERT_COOLDOWN_SEC=120      # More frequent alerts
```

**Less Sensitive (reduce noise):**
```bash
ERROR_RATE_THRESHOLD=5      # Higher threshold
WINDOW_SIZE=500             # Larger window
ALERT_COOLDOWN_SEC=600      # Less frequent alerts
```

---

## Troubleshooting

### No Alerts Being Sent

**Check Slack webhook configuration:**
```bash
# Verify webhook URL is set
docker compose exec alert-watcher env | grep SLACK

# Test webhook manually
curl -X POST YOUR_WEBHOOK_URL \
  -H 'Content-Type: application/json' \
  -d '{"text":"Test message"}'
```

**Check alert-watcher logs:**
```bash
docker compose logs alert-watcher
```

### False Positive Alerts

- Adjust `ERROR_RATE_THRESHOLD` higher
- Increase `WINDOW_SIZE` for more stable measurements
- Increase `ALERT_COOLDOWN_SEC` to reduce frequency

### Missed Failover Events

- Verify alert-watcher is running: `docker compose ps alert-watcher`
- Check log volume is mounted correctly
- Review alert-watcher logs for errors

---

## Escalation

### When to Escalate

- Multiple failovers within 1 hour
- Error rate above 10% for more than 5 minutes
- Both pools showing health issues
- Unable to resolve within 30 minutes

### Escalation Contacts

1. **On-Call Engineer:** [Contact info]
2. **DevOps Lead:** [Contact info]
3. **Engineering Manager:** [Contact info]

---

## Post-Incident Review

After resolving an incident, document:

1. Timeline of events
2. Root cause
3. Actions taken
4. Lessons learned
5. Preventive measures

Update this runbook with any new failure patterns or procedures discovered.