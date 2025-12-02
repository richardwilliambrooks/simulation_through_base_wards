# ------------------------------------------------------------------------------------------------
# Process Mapping Based on Event Log with Filters
# ------------------------------------------------------------------------------------------------

# NOTE BUILT IN R4.3.0

# Load libraries
library(tidyverse)
library(readxl)

library(bupaR)
library(processmapR)
library(ggplot2)

source("R/utils/data_utils.R")

analysis_start_date = as.Date("01/07/2024", format = "%d/%m/%Y") 
analysis_end_date = as.Date("31/12/2024", format = "%d/%m/%Y")

specialty_ls = c('320')

additional_desc = "wip"


# ------------------------------------------------------------------------------------------------
# 1. Read the Input Data
# ------------------------------------------------------------------------------------------------

# processed appointment files from data transformation file
event_log_df = read_data("secret/input/all_event_log_p.csv")

event_log_df<-event_log_df |>
  mutate(caseID = as.character(caseID))|>
  filter(act_type %in% c('group_location_move'),
         !activity %in% c('z. Not Set'))

print(n_distinct(event_log_df$caseID))
print(n_distinct(event_log_df$activity))
print(nrow(event_log_df))


# ------------------------------------------------------------------------------------------------
# 2. Read the Input Data
# ------------------------------------------------------------------------------------------------

# processed appointment files from data transformation file
metadata_log_df = read_data("secret/input/all_metadata_p.csv")

metadata_log_df<-metadata_log_df |>
  mutate(caseID = as.character(caseID),
         DIM_PATIENT_ID = paste0('P',caseID,sep = '_'))

print(n_distinct(metadata_log_df$caseID))
print(n_distinct(metadata_log_df$SPECIALTY_CODE))
print(n_distinct(metadata_log_df$POINT_OF_DELIVERY))
print(nrow(metadata_log_df))


# ------------------------------------------------------------------------------------------------
# 11. Apply Filters
# ------------------------------------------------------------------------------------------------

# Discharges between dates under Cardiology
metadata_log_df<-metadata_log_df |>
  filter(SPECIALTY_CODE %in% specialty_ls,
         DISCH_DTTM >= analysis_start_date,
         DISCH_DTTM <= analysis_end_date)


# filter event log between these dates
mask = event_log_df$caseID %in% unique(metadata_log_df$caseID)
event_log_df<-event_log_df[mask,]

print(n_distinct(event_log_df$caseID))
print(n_distinct(event_log_df$activity))
print(nrow(event_log_df))


test_meta_data_counts_df<-metadata_log_df |>
  group_by(SPECIALTY_CODE, POINT_OF_DELIVERY)|>
  reframe(spell_count = n())

# ------------------------------------------------------------------------------------------------
# 21. Create transformed data for process mining
# ------------------------------------------------------------------------------------------------

# add the resource ID
event_log_df <- event_log_df |>
  left_join(metadata_log_df |> select(caseID, POINT_OF_DELIVERY, DIM_PATIENT_ID), 
            by = c('caseID' = 'caseID'))

# add the case id
event_log_df <- event_log_df |>
  arrange(caseID, timestamp) |>
  mutate(eventID = row_number()) |>
  group_by(caseID) |>
  mutate(case_eventID = row_number())

# creating an event log for process mining - remove existing activity column for plotting
pm_eventlog <- event_log_df %>%
  eventlog(case_id = "caseID",
           activity_id = "activity",
           activity_instance_id = "eventID",
           lifecycle_id = "act_type",
           timestamp = "timestamp",
           resource_id = "DIM_PATIENT_ID")

pm_eventlog$activity = as.character(pm_eventlog$activity)

# length of the event log and list of activities
print(dim(pm_eventlog))

# count of activities
event_counts <- activities(pm_eventlog)

# ------------------------------------------------------------------------------------------------
# 12. Trace Counts
# ------------------------------------------------------------------------------------------------

# count of traces
pm_eventlog |>number_of_traces()
pm_eventlog |>trace_length()
trace_count_df <- pm_eventlog |>traces()

# list of traces against case ID
trace_case_id_df <- pm_eventlog |>trace_explorer(coverage = 1)
trace_case_id_df <- trace_case_id_df$data |>
  select(case_classifier,DIM_PATIENT_ID,trace)

colnames(trace_case_id_df) <- c('caseID','DIM_PATIENT_ID','trace')

# ------------------------------------------------------------------------------------------------
# 21. Write Outputs
# ------------------------------------------------------------------------------------------------

# traces
write_csv(trace_count_df,paste("secret/output/","ward_move_trace_count_",additional_desc,".csv",sep=""))
write_csv(trace_case_id_df,paste("secret/output/","ward_trace_case_id_",additional_desc,".csv",sep=""))

# ------------------------------------------------------------------------------------------------
# 22. Route Plots
# ------------------------------------------------------------------------------------------------

# process map with relative moves and times
pm_eventlog |>
  filter_trace_frequency(percentage = 0.85) |>
  process_map(type_nodes = frequency("relative_case"),
              type_edges = frequency("relative_case"),
              sec_edges = performance(median, "days"),
              rankdir = "LR",
              render = T)


# trace map
pm_eventlog |>trace_explorer(n_traces = 28)


# ------------------------------------------------------------------------------------------------
# 23. Emergency Patient Route Plots
# ------------------------------------------------------------------------------------------------

mask = metadata_log_df$POINT_OF_DELIVERY %in% c('Emergency')
emergency_spells = unique(metadata_log_df$caseID[mask])


# process map with relative moves and times
pm_eventlog |>
  filter(caseID %in% emergency_spells)|>
  filter_trace_frequency(percentage = 0.85) |>
  process_map(type_nodes = frequency("relative_case"),
              type_edges = frequency("relative_case"),
              sec_edges = performance(median, "days"),
              rankdir = "LR",
              render = T)


# trace map
pm_eventlog |>trace_explorer(n_traces = 28)

# ------------------------------------------------------------------------------------------------
# 24. Elective Patient Route Plots
# ------------------------------------------------------------------------------------------------

mask = metadata_log_df$POINT_OF_DELIVERY %in% c('Elective')
elective_spells = unique(metadata_log_df$caseID[mask])


# process map with relative moves and times
pm_eventlog |>
  filter(caseID %in% elective_spells)|>
  filter_trace_frequency(percentage = 0.85) |>
  process_map(type_nodes = frequency("relative_case"),
              type_edges = frequency("relative_case"),
              sec_edges = performance(median, "days"),
              rankdir = "LR",
              render = T)

# trace map
pm_eventlog |>trace_explorer(n_traces = 28)


# ------------------------------------------------------------------------------------------------
# 25. Daycase Patient Route Plots
# ------------------------------------------------------------------------------------------------

mask = metadata_log_df$POINT_OF_DELIVERY %in% c('Daycase')
daycase_spells = unique(metadata_log_df$caseID[mask])

# process map with relative moves and times
pm_eventlog |>
  filter(caseID %in% daycase_spells)|>
  filter_trace_frequency(percentage = 0.9) |>
  process_map(type_nodes = frequency("relative_case"),
              type_edges = frequency("relative_case"),
              sec_edges = performance(median, "hours"),
              rankdir = "LR",
              render = T)

# trace map
pm_eventlog |>trace_explorer(n_traces = 28)



