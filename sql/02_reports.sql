-- Open backlog: unresolved tickets with asset and technician context
SELECT t.id, t.title, t.status, t.priority, t.category,
       a.asset_tag, a.name AS asset_name, a.location,
       COALESCE(te.name, 'Unassigned') AS technician,
       t.created_at, t.sla_target_at
FROM maintenance_tickets t
JOIN assets a ON a.id = t.asset_id
LEFT JOIN technicians te ON te.id = t.technician_id
WHERE t.status <> 'CLOSED'
ORDER BY
  CASE t.priority WHEN 'URGENT' THEN 1 WHEN 'HIGH' THEN 2 WHEN 'MEDIUM' THEN 3 ELSE 4 END,
  t.sla_target_at;

-- SLA breach / at-risk: replace :now_iso and :at_risk_hours in a SQL tool
SELECT t.id, t.title, t.status, t.priority, t.sla_target_at,
       CASE WHEN t.sla_target_at < :now_iso THEN 'BREACHED' ELSE 'AT_RISK' END AS sla_state
FROM maintenance_tickets t
WHERE t.status <> 'CLOSED'
  AND t.sla_target_at <= datetime(:now_iso, '+' || :at_risk_hours || ' hours');

-- Technician workload
SELECT te.id, te.name, te.specialization,
       COUNT(CASE WHEN t.status <> 'CLOSED' THEN 1 END) AS open_tickets
FROM technicians te
LEFT JOIN maintenance_tickets t ON t.technician_id = te.id
WHERE te.active = 1
GROUP BY te.id, te.name, te.specialization
ORDER BY open_tickets DESC, te.name;

-- Repeat-asset incidents
SELECT a.id, a.asset_tag, a.name, COUNT(*) AS incident_count,
       MIN(t.created_at) AS first_incident, MAX(t.created_at) AS latest_incident
FROM maintenance_tickets t
JOIN assets a ON a.id = t.asset_id
GROUP BY a.id, a.asset_tag, a.name
HAVING COUNT(*) >= 2
ORDER BY incident_count DESC, latest_incident DESC;
