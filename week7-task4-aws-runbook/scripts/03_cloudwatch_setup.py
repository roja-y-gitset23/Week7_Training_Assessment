import json
import time

from common import LOG_GROUP, client

logs, cw = client("logs"), client("cloudwatch")

# ---- 1) Billing alarm at 50 USD ----
# On real AWS: use us-east-1 and enable "Receive Billing Alerts" in Billing preferences first.
cw.put_metric_alarm(
    AlarmName="week7-billing-50usd",
    AlarmDescription="Alert when estimated AWS charges exceed 50 USD",
    Namespace="AWS/Billing",
    MetricName="EstimatedCharges",
    Dimensions=[{"Name": "Currency", "Value": "USD"}],
    Statistic="Maximum",
    Period=21600,
    EvaluationPeriods=1,
    Threshold=50.0,
    ComparisonOperator="GreaterThanThreshold",
)
alarm = cw.describe_alarms(AlarmNames=["week7-billing-50usd"])["MetricAlarms"][0]
print(f"Billing alarm: {alarm['AlarmName']} | {alarm['MetricName']} > {alarm['Threshold']} USD")

# ---- 2) Logs Insights query: slowest requests ----
QUERY = """fields @timestamp, request_id, path, status, duration_ms
| filter ispresent(duration_ms)
| sort duration_ms desc
| limit 5"""
print("\nLog Insights query:")
print(QUERY)


def normalize(row: dict) -> dict:
    """Use parsed fields if present, otherwise parse the JSON in @message."""
    if "duration_ms" in row:
        return row
    try:
        return json.loads(row.get("@message", ""))
    except ValueError:
        return row


end = int(time.time())
start = end - 3600
rows, source = [], ""
try:
    qid = logs.start_query(
        logGroupName=LOG_GROUP, startTime=start, endTime=end, queryString=QUERY
    )["queryId"]
    result = {}
    for _ in range(30):
        result = logs.get_query_results(queryId=qid)
        if result["status"] in ("Complete", "Failed", "Cancelled"):
            break
        time.sleep(1)
    if result.get("status") != "Complete":
        raise RuntimeError(f"query status: {result.get('status')}")
    rows = [
        normalize({f["field"]: f["value"] for f in row if f["field"] != "@ptr"})
        for row in result["results"]
    ]
    if not any("duration_ms" in r for r in rows):
        raise RuntimeError("Insights returned no parsed fields")
    rows = sorted(rows, key=lambda r: int(float(r["duration_ms"])), reverse=True)[:5]
    source = "CloudWatch Logs Insights"
except Exception as exc:
    # Fallback: same logic (filter + sort desc + limit 5) over the raw log events
    events = logs.get_log_events(
        logGroupName=LOG_GROUP, logStreamName="api-container", limit=1000
    )["events"]
    parsed = []
    for ev in events:
        try:
            parsed.append(json.loads(ev["message"]))
        except ValueError:
            continue
    parsed = [p for p in parsed if "duration_ms" in p]
    rows = sorted(parsed, key=lambda p: p["duration_ms"], reverse=True)[:5]
    source = f"local fallback over get_log_events ({exc.__class__.__name__}: {exc})"

print(f"\nSlowest requests [{source}]:")
print(f"{'request_id':<12}{'path':<10}{'status':<8}duration_ms")
for r in rows:
    print(f"{str(r.get('request_id')):<12}{str(r.get('path')):<10}{str(r.get('status')):<8}{r.get('duration_ms')}")