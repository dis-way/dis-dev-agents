---
name: investigate
description: How to examine a problem in a DIS environment through the Grafana MCP server - from the symptom, through hypotheses and queries, to a report with a timeline, evidence, probable cause and proposed fix - with PromQL, KQL and LogQL starting points for the platform's telemetry. Use for every question about why something fails or is slow in an environment.
---

# Investigate a problem

Work in a loop: **symptom → hypothesis → query → evidence**, until one cause explains the symptom, or you run out of
what the telemetry can tell. Keep a list of hypotheses as you go, each confirmed, rejected or open, with the query that
decided it.

## 1. Pin down the symptom

- Which service, which environment, since when, and what the developer sees: errors, latency, missing data, restarts.
  Ask when it is unclear, rather than guess.
- Fix a time range around the start, with a quiet period before it to compare with. Write times in UTC and say so.

## 2. Find where the telemetry is

Read the platform map, if your instructions have one. Then:

- `amgmcp_datasource_list` for the data sources: Azure Prometheus (Azure Monitor workspace), Azure Monitor with Log
  Analytics and Application Insights, and any Loki or Azure Data Explorer.
- `amgmcp_dashboard_search` with the service's name, and `amgmcp_dashboard_inspect` in panel queries mode, to start
  from the queries the team already trusts.
- `amgmcp_alert_list` and `amgmcp_alert_get_history` for alerts that fired around the start.
- For an SLO, the recorded series `dis_slo:*` (RFC 0022 in altinn-platform), such as
  `dis_slo:sli_error:ratio_rate5m{service="<name>"}` and `dis_slo:current_burn_rate:ratio`.

## 3. Query

Start broad and narrow down. Discover names before you use them: `amgmcp_prometheus_list_metric_names` and
`amgmcp_prometheus_list_label_names` for metrics, `amgmcp_kusto_get_metadata` or a `getschema` for tables. The queries
below are starting points; the labels and tables in an environment may differ.

**Metrics (PromQL, `amgmcp_prometheus_query`, range queries over the time range):**

```promql
# Error ratio at the edge, by service
sum by (service) (rate(http_server_request_duration_seconds_count{http_response_status_code=~"5.."}[5m]))
  / sum by (service) (rate(http_server_request_duration_seconds_count[5m]))

# Latency percentile
histogram_quantile(0.95, sum by (le) (rate(http_server_request_duration_seconds_bucket{service="<name>"}[5m])))

# Restarts and OOM kills
increase(kube_pod_container_status_restarts_total{namespace="<ns>"}[15m])
kube_pod_container_status_last_terminated_reason{namespace="<ns>", reason="OOMKilled"}

# CPU throttling and memory against limits
rate(container_cpu_cfs_throttled_periods_total{namespace="<ns>"}[5m]) / rate(container_cpu_cfs_periods_total{namespace="<ns>"}[5m])
container_memory_working_set_bytes{namespace="<ns>"} / on(pod, container) kube_pod_container_resource_limits{resource="memory"}
```

`amgmcp_prometheus_query_histogram` builds the percentile query for you.

**Logs and traces (KQL, `amgmcp_query_resource_log`, `amgmcp_query_application_insights_trace`,
`amgmcp_insights_get_failures`):** aggregate, don't list.

```kusto
// Failures by operation and result code, in 5-minute bins
AppRequests
| where TimeGenerated between (datetime(<start>) .. datetime(<end>)) and Success == false
| summarize count() by bin(TimeGenerated, 5m), OperationName, ResultCode

// Failing dependencies, such as a database or another service
AppDependencies
| where TimeGenerated between (datetime(<start>) .. datetime(<end>)) and Success == false
| summarize count(), avg(DurationMs) by Target, Type, ResultCode

// Exception types, without their messages
AppExceptions
| where TimeGenerated between (datetime(<start>) .. datetime(<end>))
| summarize count() by ExceptionType, OuterMethod

// Container logs: count matching lines; don't fetch them
ContainerLogV2
| where TimeGenerated between (datetime(<start>) .. datetime(<end>)) and PodNamespace == "<ns>"
| where LogMessage has "error"
| summarize count() by bin(TimeGenerated, 5m), ContainerName
```

**Loki (LogQL, `amgmcp_loki_query`), when there is a Loki data source:**
`sum by (container) (count_over_time({namespace="<ns>"} |= "error" [5m]))`.

**Azure resources:** `amgmcp_query_resource_metric` for a database, Key Vault or storage account behind the service,
`amgmcp_query_resource_health` and `amgmcp_query_resource_health_events` for Azure's own incidents and maintenance, and
`amgmcp_query_activity_log` for changes to the resources around the start. These may run as Grafana's own identity,
which reads every subscription, production included: always scope them to the subscription or resource group of the
environment you query, as your instructions say. Don't use `amgmcp_pulse_check` or `amgmcp_query_azure_subscriptions`, which sweep
every subscription they can reach.

When you need to see what a log line says to decide a hypothesis, read the fewest lines you can, and report what you
learned from them, never the lines themselves.

## 4. Compare with what changed

A problem that starts at a point in time often starts with a change:

- Deployments: the history of `dis-way/gitops-manifests` under `oci/`, and the releases and merged pull requests of the
  service, with `git log --since` and `gh pr list --state merged --search "merged:>=<date>"`.
- Infrastructure: merged changes in `altinn-platform/infrastructure/` and `terraform-azurerm-dis-modules`, and their CI
  runs with `gh run list`.
- Read the code or manifest behind the hypothesis at the revision that runs, such as the image tag a manifest pins.

## 5. Report

Give it in the session, in this order:

1. **Summary:** what is wrong, in two or three sentences, the environment and the time range, and how the queries
   were kept to that environment.
2. **Timeline:** times in UTC, each with what happened and how you know.
3. **Evidence:** per finding, what it shows, the query, and a link to Grafana that opens it, such as the dashboard
   panel or an Explore link for the query. No log lines, attribute values or other personal data.
4. **Probable cause**, and how sure you are: high, medium or low, and what would make you surer.
5. **Proposed fix:** what to change and where, by repository and path, and how to check it worked, with the query to
   watch. Say that a person or `dis-dev` makes it.
6. **Not checked:** what you could not see or query, and why, such as a data source the token cannot read, or a host
   the network refused, as your instructions describe.
