# Python Imports
import numpy as np
import pandas as pd
import os
import datetime as dt

from utils_data_extract import (purge_and_sort_event_log_only_with_changed_status,
                                remove_short_event_stays,
                                combined_home_today_as_msft,
                                load_global_params_from_json,
                                load_event_log_data,
                                load_data_sql_or_file,
                                merge_ssu_onto_metadata)

pd.set_option('mode.chained_assignment', None)

start_state_dct = {
    'bed_request': 'z. Not Set'
    , 'discharge_pathway_change': 'z. Not Set'
    , 'discharge_plan_change': 'z. Not Set'
    , 'home_today_change': 'No'
    , 'msft_status_change': 'MSFT_No'}

# data columns
spell_col = 'caseID'
patient_col = 'DIM_PATIENT_ID'
time_col = 'timestamp'

# configuration file
config_file = 'static/data_extraction_params.json'  # to re-run the data for csv for development

# columns that should be integer strings
cols_int_string_ls = [spell_col, 'ADM_SPECIALTY_CODE','ADM_DEST_CODE','ADM_METH_CODE',
                      'DISCH_SPECIALTY_CODE','DISCH_DEST_CODE','DISCH_METH_CODE']

# -------------------------------------------------------------------------------------------------------------------
# 0. Set-Up
# -------------------------------------------------------------------------------------------------------------------
dt_run_start = dt.datetime.now()
s_run_start = dt_run_start.strftime('%Y_%m_%d_%H_%M')
print('0. STARTED', dt_run_start)

# get the paths
wk_path = os.getcwd()
output_path = os.path.join(wk_path, 'secret/input')

# load parameters
global_params = load_global_params_from_json(
    config_file,
    parse_data_definitions=True,
    definitions_block_name='data_definitions'
)

# whether to extract spells of patients who are still in hospital
b_include_patients_in_hospital = global_params['data_definitions']['base'].get(
    'include_patients_in_hospital', True)

# wards to be renamed (old wards or a need to recombine)
ward_rename_dct = global_params.get('ward_rename',{'WB3F': 'WB3','WB3M': 'WB3'})

# short activity states to be filtered out
short_state_filter_conditions_dct = global_params.get('short_state_filter_conditions',{})

# file date appended to file - set to 'p' for production and run_start for debugging
s_file_date = global_params['data_definitions']['base'].get('output_filename_append', '_' + s_run_start)

# -------------------------------------------------------------------------------------------------------------------
# 1. Data Extract
# -------------------------------------------------------------------------------------------------------------------
print('1. EXTRACT DATA', dt.datetime.now())

# load event log data
event_log_df, metadata_df = load_event_log_data(global_params.get('event_log_data'))

# cast data formats correctly
for col in cols_int_string_ls:
    if col in metadata_df.columns:
        if np.issubdtype(metadata_df[col].dtype, np.number):
            metadata_df[col] = metadata_df[col].astype(int).astype(str)

for col in [spell_col, 'activity']:
    if col in event_log_df.columns:
        if np.issubdtype(event_log_df[col].dtype, np.number):
            event_log_df[col] = event_log_df[col].astype(int).astype(str)

# obtain Site Service Unit (SSU) data from TED
ssu = load_data_sql_or_file(global_params.get('ssu_data'),
                            server=global_params.get('sql_config').get('sql_server'),
                            db=global_params.get('sql_config').get('sql_db'),
                            cols_as_int_string_ls=cols_int_string_ls)

# merge ssu onto metadata
metadata_df = merge_ssu_onto_metadata(metadata_df, ssu)

print('META DATA DF', metadata_df.shape, metadata_df['ADMIT_DTTM'].min(), metadata_df['DISCH_DTTM'].min(),
      metadata_df['DISCH_DTTM'].max(), metadata_df[spell_col].nunique(), metadata_df[patient_col].nunique())

print('EVENT LOG DF', event_log_df.shape, event_log_df['timestamp'].min(), event_log_df['timestamp'].max(),
      event_log_df[spell_col].nunique())
print(event_log_df['act_type'].value_counts())

# -------------------------------------------------------------------------------------------------------------------
# 11. Add Starting Defaults to the Event Log
# -------------------------------------------------------------------------------------------------------------------
print('11. ADD EVENT LOG STARTING POINTS', dt.datetime.now())

# add default starting conditions onto the event log
first_time_df = event_log_df[[spell_col, 'timestamp']].groupby(spell_col).min()

# get the first activity at minimum timestamp default alt condition
for act_type in event_log_df['act_type'].unique():
    first_default_activity = start_state_dct.get(act_type, None)

    if first_default_activity is not None:
        first_act_default_df = first_time_df.copy().reset_index()
        first_act_default_df['act_type'] = act_type
        first_act_default_df['activity'] = first_default_activity
        event_log_df = pd.concat([first_act_default_df, event_log_df], axis=0)


# -------------------------------------------------------------------------------------------------------------------
# 12. Event Log Processing
# -------------------------------------------------------------------------------------------------------------------
print('12. EVENT LOG PROCESSING', dt.datetime.now())

# rename some wards
act_mask = event_log_df['act_type'].isin(['location_move'])
event_log_df.loc[act_mask, 'activity'] = event_log_df.loc[act_mask, 'activity'].replace(ward_rename_dct)

# remove discharge pathways that are entered in error
mask = (event_log_df['act_type'].isin(['discharge_pathway_change'])) & (event_log_df['activity'].isin(['.']))
event_log_df = event_log_df[~mask]

# add combined home today and medically safe
if 'msft_status_change' in event_log_df['act_type'].unique():
    data_add_df = combined_home_today_as_msft(event_log_df)
    event_log_df = pd.concat([event_log_df, data_add_df])

# remove activities who have been in state for a short time (quick fixed recording errors)
short_act_type_ls = short_state_filter_conditions_dct.get("act_types",None)
short_act_time_mins = short_state_filter_conditions_dct.get("time_mins",15)

if short_act_type_ls is not None:
    event_log_df = remove_short_event_stays(event_log_df, act_type_ls=short_act_type_ls, time_limit_min=15,
                             spell_col=spell_col, time_col = 'timestamp')

# purge and sort the event log
event_log_df = purge_and_sort_event_log_only_with_changed_status(event_log_df).reset_index(drop = True)

print('SHORT_ACT FILT EVENT LOG DF', event_log_df.shape, event_log_df['timestamp'].min(), event_log_df['timestamp'].max(),
      event_log_df[spell_col].nunique())


# -------------------------------------------------------------------------------------------------------------------
# 21. Apply Ward Groupings
# -------------------------------------------------------------------------------------------------------------------
print('21. APPLY WARD GROUPINGS', dt.datetime.now())

grouping_dct = global_params.get('grouping_data',{})
add_grouping = grouping_dct.get('from_csv',False)

if add_grouping:
    grouping_path = grouping_dct.get('parent_dir','static')
    grouping_file = grouping_dct.get('fp','ward_grouping.csv')

    filename = os.path.join(grouping_path, grouping_file)
    ward_grouping_df = pd.read_csv(filename, index_col=0)
    ward_group_dct = ward_grouping_df.to_dict()['ward_group']
    ward_group_dct['EXIT'] = 'EXIT'

    mask = event_log_df['act_type'].isin(['location_move']) & ~event_log_df['activity'].isin(['z. Not Set'])
    ward_group_event_log_df = event_log_df[mask]

    ward_group_event_log_df['act_type'] = 'group_location_move'

    ward_group_event_log_df['activity'] = ward_group_event_log_df['activity'].map(ward_group_dct)
    ward_group_event_log_df['activity'] = ward_group_event_log_df['activity'].fillna('z.OTHER')

    event_log_df = pd.concat([event_log_df, ward_group_event_log_df])

event_log_df = purge_and_sort_event_log_only_with_changed_status(event_log_df).reset_index(drop = True)



# -------------------------------------------------------------------------------------------------------------------
# 31. Annonymise Meta Data for Simulation
# -------------------------------------------------------------------------------------------------------------------
print('31. ANNONYMISE META DATA', dt.datetime.now())

# Take a copy of the data
metadata_anon_df = metadata_df

# Define Missing Elective Methods
elective_method_ls = ['11','12','13', '2C', '82', '2A', '83','32', '81']
point_of_delivery_ls = ['Emergency', 'Elective', 'Daycase']


mask_pod_undefined = ~metadata_anon_df['POINT_OF_DELIVERY'].isin(point_of_delivery_ls)
mask_adm_el = metadata_anon_df['ADM_METH_CODE'].isin(point_of_delivery_ls)

mask = mask_pod_undefined & mask_adm_el
metadata_anon_df.loc[mask,'POINT_OF_DELIVERY'] = 'Elective'

mask = mask_pod_undefined & ~mask_adm_el
metadata_anon_df.loc[mask,'POINT_OF_DELIVERY'] = 'Emergency'

print(metadata_anon_df['POINT_OF_DELIVERY'].value_counts())

# Define missing specialty
metadata_anon_df['SPECIALTY_CODE'] = metadata_anon_df['DISCH_SPECIALTY_CODE']
mask = metadata_anon_df['SPECIALTY_CODE'].isna()
metadata_anon_df.loc[mask,'SPECIALTY_CODE'] = metadata_anon_df['ADM_SPECIALTY_CODE']

print(metadata_anon_df['SPECIALTY_CODE'].value_counts())

# Create (another form of) pseudo ID
metadata_anon_df['pseudoCaseID'] = 1000 + np.arange(len(metadata_anon_df))
caseIDmap_dct = metadata_anon_df[['caseID','pseudoCaseID']].set_index('caseID',drop=True).to_dict()['pseudoCaseID']
metadata_anon_df['caseID'] = metadata_anon_df['pseudoCaseID']

# select columns to output
col_ls = ['caseID','ADMIT_DTTM', 'DISCH_DTTM','POINT_OF_DELIVERY','SPECIALTY_CODE','DISCH_DEST_CODE']
metadata_anon_df = metadata_anon_df[col_ls]

# -------------------------------------------------------------------------------------------------------------------
# 32. Annonymise Event Log Data for Simulation
# -------------------------------------------------------------------------------------------------------------------
print('32. ANNONYMISE EVENT LOG DATA', dt.datetime.now())

event_log_anon_df = event_log_df

mask = event_log_anon_df['act_type'].isin(['group_location_move'])
event_log_anon_df = event_log_anon_df[mask]

event_log_anon_df['caseID'] = event_log_anon_df['caseID'].map(caseIDmap_dct)
event_log_anon_df = event_log_anon_df.dropna(subset = 'caseID')
event_log_anon_df['caseID'] = event_log_anon_df['caseID'].astype(int)

col_ls = [x for x in event_log_anon_df.columns if x not in ['pseudoCaseID']]
event_log_anon_df = event_log_anon_df[col_ls]

# -------------------------------------------------------------------------------------------------------------------
# 21. SAVE DATA
# -------------------------------------------------------------------------------------------------------------------
print('21. SAVE DATA', dt.datetime.now())

output_filename = os.path.join(output_path, 'all_event_log' + s_file_date + '.csv')
event_log_anon_df.reset_index(drop=True)
event_log_anon_df.index.name = 'E_ID'
event_log_anon_df.to_csv(output_filename)

output_filename = os.path.join(output_path, 'all_metadata' + s_file_date + '.csv')
metadata_anon_df.reset_index(drop=True)
metadata_anon_df.index.name = 'M_ALL_ID'
metadata_anon_df.to_csv(output_filename)

# -------------------------------------------------------------------------------------------------------------------
# 99. COMPLETE
# -------------------------------------------------------------------------------------------------------------------
print('99. COMPLETE', dt.datetime.now())
run_duration = (dt.datetime.now() - dt_run_start).total_seconds()
print('TIME TAKEN', run_duration)