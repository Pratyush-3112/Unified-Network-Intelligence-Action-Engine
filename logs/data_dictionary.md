# Data dictionary

## Tables
| Table | Rows | Source | Notes |
|---|---|---|---|
| cooper_cells | 84 | COOPER topology (84 cells, 12 sites) + our additions | Topology is from COOPER (itself a synthetic dataset modelled on a real 5G network). Vendor per site is synthetic; lat/lon are anchored on an arbitrary city centre because COOPER is anonymised. |
| cooper_kpi_hourly | 62,496 | COOPER hourly counters, KPIs derived with 3GPP formulas | 31 days x 84 cells, hourly. Throughput = volume / time; CQI, availability and SA-only success rates derived by us. No call-drop or latency data exists. |
| cooper_customers | 84 | Generated, sized from each cell's real busy-hour load | Synthetic: customers, ARPU (INR), critical sites, baseline sentiment. |
| cooper_incidents_raw | 301 | Detected by robust z-score rules on the COOPER KPIs | Derived. Thresholds were chosen by us to get a workable volume; COOPER's own anomaly labels were empty. |
| incidents_final | 301 | Incidents + customers + Priority Score + TelecomTS evidence | Priority Score is a transparent weighted formula. Radio evidence comes from real TelecomTS records of a mapped fault type. |
| engineers | 12 | Generated (Faker + rules) | Synthetic. True skill per vendor x incident type is kept in engineers_hidden_truth.csv for evaluation only. |
| fix_catalogue | 25 | Hand-written common RAN actions | 25 fixes; parameter values are filled from each cell's real topology (tilt, azimuth, PCI, bandwidth). |
| tickets_final | 301 | Skeleton simulated from hidden engineer skill; text written by gpt-6-luna | Live tickets keep their resolution columns as held-out ground truth: the platform must not read them. |
| complaints | 241 | Text written by gpt-6-luna | Count scales with customers affected. |

## External sources
- COOPER (CelfAI/COOPER on Hugging Face). Licence: Apache-2.0 per the dataset metadata; the README licence section is blank, so cite the COOPER paper and confirm.
- TelecomTS (AliMaatouk/TelecomTS on Hugging Face). Licence: MIT per the repository page. Lab 5G testbed; anomalies are real jamming runs plus injected synthetic faults.
- gpt-6-luna (OpenAI API) wrote all ticket text and complaints.

## Limitations to state in the report
1. COOPER is synthetic (modelled on real 5G data) and 5G only; TelecomTS is a lab testbed, not an operator network.
2. No call-drop or latency data exists in either source, so the Priority Score uses throughput, channel quality, load, availability and (SA cells only) success rates.
3. Incident thresholds, the issue-to-fault mapping, vendors, customers, engineers and fixes are our own design choices.
4. The Priority Score is a weighted formula, not a learned model.
5. LLM text can contain small invented details; verification measured how often.
6. All evaluation is on synthetic data and shows feasibility, not real-world accuracy.
7. COOPER only labels days 'day 01'..'day 31'. Its weekly rhythm implies day 1 is a Monday, so we mapped day 1 to Mon 5 Oct 2026 (an assumption).
8. Data day 1 differs from all other days (night traffic about 3x, cells not sleeping) and is excluded from incident detection as a start-of-data artefact.
9. The incident baseline is per cell, hour of day and weekday/weekend, because weekends carry less traffic.

## Columns
- **cooper_cells** (84 rows): cell_id, site_id, sector, vendor, technology, band, operation_mode, tech_profile, duplex, dl_bandwidth_mhz, pci, azimuth_deg, mech_tilt_deg, elec_tilt_deg, h_beamwidth_deg, antenna_height_m, ground_height_m, x_m, y_m, lat, lon, neighbours_other_sites
- **cooper_kpi_hourly** (62,496 rows): cell_id, timestamp, hour_idx, split, load_users, thp_dl_mbps, thp_ul_mbps, dl_volume_gb, ul_volume_gb, mean_cqi, low_cqi_share, cqi_reports, fault_unavail_s, manual_unavail_s, energy_saving_s, availability_pct, rrc_attempts, rrc_success_pct, ho_attempts_in, ho_success_pct, ho_fail_admit, uectx_attempts, uectx_success_pct, quality_flag
- **cooper_customers** (84 rows): cell_id, customer_count, arpu_monthly, currency, critical_site, critical_type, sentiment_baseline
- **cooper_incidents_raw** (301 rows): incident_id, cell_id, issue_type, start_time, end_time, hours, severity_z, mean_load_users, mean_thp_mbps, min_thp_mbps, min_cqi, max_low_cqi_share, max_unavail_s, thp_drop_pct, evidence, is_sa_cell
- **incidents_final** (301 rows): incident_id, cell_id, issue_type, start_time, end_time, hours, severity_z, mean_load_users, mean_thp_mbps, min_thp_mbps, min_cqi, max_low_cqi_share, max_unavail_s, thp_drop_pct, evidence, is_sa_cell, vendor, site_id, band, operation_mode, zone, elec_tilt_deg, azimuth_deg, pci, dl_bandwidth_mhz, customer_count, arpu_monthly, currency, critical_site, critical_type, sentiment_baseline, sev_pct, impact_share, customers_affected, revenue_at_risk, priority_score, priority_label, telecomts_type, telecomts_record_id, radio_evidence, status
- **engineers** (12 rows): engineer_id, name, base_zone, primary_vendor, secondary_vendor, specialities, years_experience, availability, current_workload
- **fix_catalogue** (25 rows): fix_id, issue_type, vendor, fix_name, parameter, change_rule, root_cause, base_success
- **tickets_final** (301 rows): ticket_id, incident_id, cell_id, vendor, site_id, issue_type, priority_label, priority_score, status, resolved_by, attempts, fix_id, fix_name, parameters_changed, root_cause, outcome, response_minutes, resolution_minutes, opened_at, closed_at, telecomts_type, telecomts_record_id, radio_evidence, symptom_text, engineer_notes, text_source
- **complaints** (241 rows): complaint_id, incident_id, cell_id, timestamp, text, sentiment_score