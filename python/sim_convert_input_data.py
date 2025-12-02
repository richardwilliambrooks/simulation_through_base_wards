# Python Imports
import numpy as np
import pandas as pd
import pandas.api.types as pdtype
import os
import datetime as dt


from utils.utils_eventlog_processing import (purge_and_sort_event_log_only_with_changed_status,
                                             explode_ward_moves_los)

pd.set_option('mode.chained_assignment', None)

# -------------------------------------------------------------------------------------------------------------------
# 0. Set-Up
# -------------------------------------------------------------------------------------------------------------------
dt_run_start = dt.datetime.now()
print('0. STARTED', dt_run_start)
s_run_start = dt_run_start.strftime('%Y_%m_%d_%H_%M')

# get the paths
wk_path = os.getcwd()
data_path = os.path.join(wk_path, 'secret/input')
output_path = os.path.join(wk_path, 'secret/intermediate')

# columns
spell_col = 'caseID'

event_log_csv = 'all_event_log_p'
meta_data_csv = 'all_metadata_p'
act_type_move = 'group_location_move'

s_file_date = 'p'

# -------------------------------------------------------------------------------------------------------------------
# 1. Load Data
# -------------------------------------------------------------------------------------------------------------------
print('1. LOAD DATA', dt.datetime.now())

filename = os.path.join(data_path, meta_data_csv + '.csv')
metadata_df = pd.read_csv(filename)

time_col_ls = [x for x in metadata_df.columns if 'DTTM' in x]
for col in time_col_ls:
    metadata_df[col] = pd.to_datetime(metadata_df[col], errors = 'coerce')

str_int_col_ls = [x for x in metadata_df.columns if 'CODE' in x] + [spell_col]
for col in str_int_col_ls:
    if pdtype.is_numeric_dtype(metadata_df[col]):
        metadata_df[col] = metadata_df[col].map('{:.0f}'.format)

print('ACTIVITY DF', metadata_df.shape,
      metadata_df['ADMIT_DTTM'].min(), metadata_df['DISCH_DTTM'].max(),
      metadata_df.columns)

# -------------------------------------------------------------------------------------------------------------------
# 2. Load Event Log Data
# -------------------------------------------------------------------------------------------------------------------
print('2. LOAD EVENT_LOG', dt.datetime.now())

# Load event log data
filename = os.path.join(data_path, event_log_csv + '.csv')
event_log_df = pd.read_csv(filename, index_col=0)
time_col_ls = [x for x in event_log_df.columns if 'timestamp' in x]
for col in time_col_ls:
    event_log_df[col] = pd.to_datetime(event_log_df[col])

# convert spell to string
event_log_df.dropna(subset = spell_col, inplace = True)
if np.issubdtype(event_log_df[spell_col].dtype, np.number):
    event_log_df[spell_col] = event_log_df[spell_col].astype(int).astype(str)

# -------------------------------------------------------------------------------------------------------------------
# 11. Filter Event Log Data to Match Meta Data
# -------------------------------------------------------------------------------------------------------------------
print('11. Filter Data', dt.datetime.now())

# spells within admission dates
spell_ls = metadata_df[spell_col].unique()

# set if elective of non-elective
metadata_df['entity_name'] = 'EL'
mask = metadata_df['POINT_OF_DELIVERY'].isin(['Emergency'])
metadata_df.loc[mask,'entity_name'] = 'NEL'

print('META DATA FILTERED DF', metadata_df.shape,
      metadata_df['ADMIT_DTTM'].min(), metadata_df['DISCH_DTTM'].max())

print(metadata_df['entity_name'].value_counts())

# -------------------------------------------------------------------------------------------------------------------
# 12. Purge Event Log Data
# -------------------------------------------------------------------------------------------------------------------
print('12. Purge Event Log Data', dt.datetime.now())

# remove spells that have not been discharged
mask = ~metadata_df['DISCH_DTTM'].isna()
metadata_df = metadata_df[mask]

# event log to match the metda data
mask = event_log_df[spell_col].isin(spell_ls)
event_log_df = event_log_df[mask]

# purge the event log so sorted and only changed status
mask = event_log_df['act_type'].isin([act_type_move])
event_log_df = purge_and_sort_event_log_only_with_changed_status(event_log_df[mask])

print('EVENT LOG FILTERED DF', event_log_df.shape, event_log_df['timestamp'].min(), event_log_df['timestamp'].max(),
      event_log_df[spell_col].nunique())

print(event_log_df['act_type'].value_counts())

# -------------------------------------------------------------------------------------------------------------------
# 21. Durations per Move
# -------------------------------------------------------------------------------------------------------------------
print('21. Durations per Move', dt.datetime.now())

# get length of stay
event_log_df['los'] = event_log_df.groupby(spell_col)['timestamp'].shift(-1) - event_log_df['timestamp']
event_log_df['los'] = event_log_df['los'].apply(lambda x: x.total_seconds()/3600)

# -------------------------------------------------------------------------------------------------------------------
# 22. Create Schedule by Pivoting Durations into a wide Format
# -------------------------------------------------------------------------------------------------------------------
print('22. Pivot Move Data', dt.datetime.now())

col_ls = [spell_col, 'timestamp','activity','los']
df = event_log_df[col_ls].dropna().reset_index(drop=True)

event_log_duration_df = pd.DataFrame([explode_ward_moves_los(sub) for _, sub in df.groupby(spell_col)])

# -------------------------------------------------------------------------------------------------------------------
# 23. Add on POD from metadata
# -------------------------------------------------------------------------------------------------------------------
print('23. Add POS to Schedule', dt.datetime.now())

schedule_df = pd.merge(metadata_df[[spell_col,'entity_name']],event_log_duration_df, how = 'left',on = spell_col)

schedule_df = schedule_df.sort_values(by = 'arrival_timestamp')

# -------------------------------------------------------------------------------------------------------------------
# 98. Output Files
# -------------------------------------------------------------------------------------------------------------------
print('98. OUTPUT_FILES', dt.datetime.now())

output_filename = os.path.join(output_path,event_log_csv + '_schedule_' +  s_file_date + '.csv')
schedule_df.to_csv(output_filename)

# -------------------------------------------------------------------------------------------------------------------
# 99. COMPLETE
# -------------------------------------------------------------------------------------------------------------------
print('99. COMPLETE', dt.datetime.now())
run_duration = (dt.datetime.now() - dt_run_start).total_seconds()
print('TIME TAKEN', run_duration)