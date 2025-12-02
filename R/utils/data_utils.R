# ------------------------------------------------------------------------------------------------
# Utility Functions for Reading and Processing Data
# ------------------------------------------------------------------------------------------------

# Load libraries
library(tidyverse)
library(dplyr)
library(readxl)

# ------------------------------------------------------------------------------------------------
# read_data
# reads data from csv file - casting any columns with DTTM as datetime
#
# inputs : data_file_path (str) - file path and name
#
# outputs : data_df (dataframe) - data as a dataframe
# ------------------------------------------------------------------------------------------------
read_data <-function(data_file_path){
  
  data_df<-read_csv(data_file_path)
  mask =  colnames(data_df) %in% grepl("DTTM",colnames(data_df))
  time_col_ls = colnames(data_df)[mask]
  for (col in time_col_ls) {data_df[[col]]<-strptime(data_df[[col]],format = "%Y-%m-%d %H:%M:%S")}
  
  return(data_df)
}

# ------------------------------------------------------------------------------------------------
# read_scan_data
# reads data from csv file - casting any columns with DTTM as datetime
#
# inputs : data_file_path (str) - file path and name
#          time_col_ls (ls str) - columns to be converted to time
#          val_col_ls (ls str) - value columns to be included
#
# outputs : data_df (dataframe) - data as a dataframe
# ------------------------------------------------------------------------------------------------

read_scan_data<-function(file_path, time_col_ls, val_col_ls, start_date, end_date, 
                         clip_week = TRUE,
                         week_blocks = 4){
  
  data_df <- read_data(file_path)
  colnames(data_df) = gsub(" ", "_", colnames(data_df))
  colnames(data_df) = gsub("-", "_", colnames(data_df))
  
  
  for (col in time_col_ls) {
    data_df[[col]]<-strptime(data_df[[col]],format = "%Y-%m-%d %H:%M:%S")
  }
  
  data_df <- data_df %>%
    select(all_of(c("Event_Date",val_col_ls,time_col_ls))) %>%
    mutate(midnight_time = strptime(paste(Event_Date, '0:00:01', sep = " "),format = "%Y-%m-%d %H:%M:%S"),
           Exam_Start_Hour = as.numeric(difftime(Exam_Start_time,midnight_time, units = 'hours')),
           Exam_End_Hour = as.numeric(difftime(Exam_End_time,midnight_time, units = 'hours')),
           Exam_Overnight = ifelse(Exam_End_Hour>=24, 'Y','N'),
           Exam_End_Hour = ifelse(Exam_End_Hour>=24, NA, Exam_End_Hour),
           Event_Date = as.Date(Event_Date)) %>%
    select(!midnight_time) %>% 
    filter(Start_to_Exam_End > 0,
           Event_Date >= start_date,
           Event_Date <= end_date)%>%
    mutate(Event_Weekday = wday(Event_Date, label = TRUE),
           Event_Week = floor_date(as.Date(Event_Date), unit = "week",week_start = 1),
           Event_Month = format_ISO8601(Event_Date, precision = "ym"),
           Event_Quarter = as.Date(as.yearqtr(Event_Date, format = "Q%q/%y"), frac = 0),
           Event_Year = format_ISO8601(Event_Date, precision = "y"))
  
  # ensure the data spans all week
  if (clip_week){
  data_df <- data_df %>%
    filter(Event_Date >= min(Event_Week) + 7,
           Event_Date < max(Event_Week))
  }
  
  return(data_df)
  
}

# ------------------------------------------------------------------------------------------------
# add_week_block
# adds an Event Week Block which is first date in a block of weeks at X week intervals
#
# inputs : data_df (dataframe) - data as a dataframe
#          start_date (timestamp) - starting point for the first date
#          week_blocks (int) - blocks of weeks
#
# outputs : data_df (dataframe) - data as a dataframe including Event_Week_Block
# ------------------------------------------------------------------------------------------------

add_week_block <-function(data_df, start_date, week_blocks = 4)
{
  first_event_week = floor_date(as.Date(start_date), unit = "week",week_start = 1)
  
  data_df <- data_df |>
    mutate(Days_Since_First_Week = as.integer(Event_Week - first_event_week),
           Days_Since_First_Week = Days_Since_First_Week %/% (week_blocks * 7),
           Event_Week_Block = first_event_week + Days_Since_First_Week * 7 * week_blocks)%>%
    select(!c(Days_Since_First_Week,Days_Since_First_Week))
  
  return(data_df)
}

# ------------------------------------------------------------------------------------------------
# 
# reads data from csv file - casting any columns with DTTM as datetime
#
# inputs : data_df (dataframe) - input data
#          split_cat (str) - name of column
#          split_bin (numeric collection) - splits of bins
#          split_cat (text collection) - label of bins
#
# outputs : splits_df (dataframe) - counts between each bin by category
# ------------------------------------------------------------------------------------------------
bin_split_data<-function(data_df, split_cat, val_cat, split_bin, split_label){
  
  data_df[,'split_cat'] = data_df[,split_cat]
  data_df[,'val_cat'] = data_df[,val_cat]
  
  splits_df<-data_df %>%
  mutate(cat = cut(val_cat,breaks= split_bin, labels = split_label,
                          include.lowest = FALSE))%>%
  group_by(split_cat,cat)%>%
  summarise(split_count = n())%>%
  pivot_wider(names_from=cat, values_from =split_count, values_fill = 0)%>%
  mutate(total_count = rowSums(across(where(is.numeric)))) %>%
  mutate(across(c(where(is.numeric), -total_count), ~ . / total_count))

  return(splits_df)
}

# ------------------------------------------------------------------------------------------------
# 
# count_with_all_stats - descriptive statistics - counts, max/mean/min and percentiles
#
# inputs : data_df (dataframe) - input data
#          day_col (str) - name of column with days
#          cat_col (str) - name of category column
#          pc_seq - percentiles to be extracted
#
# outputs : cat_stats_df (dataframe) - descriptive stats by category
# ------------------------------------------------------------------------------------------------

count_with_all_stats<-function(data_df, day_col, cat_col, pc_seq = c(0.1,0.25,0.5,0.75,0.9)){
  
  df<-data_df
  df[,'cat'] = df[,cat_col]
  df[,'day_cat'] = df[,day_col]
  df<-df %>%
    select(day_cat,cat)
  
  count_df<-df %>% 
    group_by(day_cat,cat)%>%
    summarise(cat_count = n())
  
  all_count_df<-df %>% 
    group_by(day_cat)%>%
    summarise(cat_count = n())
  
  all_count_df[,'cat'] = 'ALL'
  
  combined_df = rbind(count_df, all_count_df)
  
  cat_perc_stats_df<-combined_df%>%
    group_by(cat)%>%
    summarise(metric = list(paste0('PC',as.character(100*pc_seq))), 
              metric_count = list(quantile(cat_count, pc_seq, na.rm = TRUE)))%>%
    unnest(cols = c(metric, metric_count))
  
  cat_stats_df<-combined_df%>%
    group_by(cat)%>%
    summarise(n_count = n(),
              sum_count = sum(cat_count),
              min_count = min(cat_count),
              mean_count = mean(cat_count),
              max_count = max(cat_count))%>%
    pivot_longer(!cat, names_to = 'metric', values_to = 'metric_count')
  
  cat_stats_df<-rbind(cat_stats_df,cat_perc_stats_df)
  
  return(cat_stats_df)
  
}

# ------------------------------------------------------------------------------------------------
# procedure_duration_and_missing_counts - get missing recording times, average and mean duration
#
# ------------------------------------------------------------------------------------------------

procedure_duration_and_missing_counts<-function(df, group_ls){
  
  procedure_recording_counts_df<-df |>
    group_by_at(group_ls) |>
    reframe(procedure_count = n(),
            ,times_missing = sum(Start_to_Exam_End_error)
            ,fraction_times_missing = round(sum(times_missing/procedure_count),3))
  
  procedure_recording_times_df<-df |>
    filter(!Start_to_Exam_End_error) |>
    group_by_at(group_ls) |>
    reframe(duration_pc50 = round(quantile(Start_to_Exam_End,.5),2))
  
  procedure_recording_count_times_df<-procedure_recording_counts_df |>
    left_join(procedure_recording_times_df)
  
  procedure_between_times_df<-df|>
    filter(!is.na(Since_Last_Procedure),
           !Start_to_Exam_End_error) |>
    group_by_at(group_ls) |>
    reframe(gap_pc30 = round(quantile(Since_Last_Procedure,.3),2),
            gap_pc40 = round(quantile(Since_Last_Procedure,.4),2),
            gap_pc50 = round(quantile(Since_Last_Procedure,.5),2),
            gap_pc60 = round(quantile(Since_Last_Procedure,.6),2),
            gap_pc70 = round(quantile(Since_Last_Procedure,.7),2),
            gap_pc80 = round(quantile(Since_Last_Procedure,.8),2),
            gap_pc90 = round(quantile(Since_Last_Procedure,.9),2))
  
  procedure_recording_count_times_df<-procedure_recording_count_times_df |>
    left_join(procedure_between_times_df)
  
  return(procedure_recording_count_times_df)
  
  
}

# ------------------------------------------------------------------------------------------------
# procedure_duration_and_missing_counts_delta - get stats before and after a split date and delta
#
# ------------------------------------------------------------------------------------------------

procedure_duration_and_missing_counts_delta<-function(df, group_ls){
  
  df<-procedure_duration_and_missing_counts(data_df, c('split_period',group_ls))
  
  before_df <- df |>
    filter(split_period %in% c('BEFORE'))|>
    select(!split_period)
  
  after_df <- df |>  
    filter(!split_period %in% c('BEFORE'))|>
    select(!split_period)
  
  col_ls = colnames(after_df)
  numeric_col_ls = names(dplyr::select_if(after_df,is.numeric))
  numeric_col_mask = col_ls %in% numeric_col_ls
  group_col_ls = col_ls[!numeric_col_mask]
  
  old_col_ls <- col_ls
  old_col_ls[numeric_col_mask] = paste(col_ls[numeric_col_mask],'old',sep='_')
  colnames(before_df) = old_col_ls
  
  all_df <- after_df |>
    left_join(before_df, by = group_col_ls)
  
  for (col in numeric_col_ls)
  {
    old_col = paste(col,'old',sep='_')
    delta_col = paste(col,'delta',sep='_')
    
    all_df[, delta_col] = all_df[, col] - all_df[, old_col] 
  }
  
  return(all_df)
}

# ------------------------------------------------------------------------------------------------
# inline functions
# ------------------------------------------------------------------------------------------------

# Not in
'%!in%' <- function(x,y)!('%in%'(x,y))

# 90th percentile of a list
p90 <- function(x, ...) {
  quantile(x, probs = 0.9, ...)
}

# 90th percentile of a list
p10 <- function(x, ...) {
  quantile(x, probs = 0.1, ...)
}
