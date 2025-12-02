import pandas as pd
import pandas.api.types as pdtype
import numpy as np
import datetime as dt
import sys
import os

import utils.utils_eventlog_processing as utevp
pd.set_option('mode.chained_assignment', None)


def transform_simulation_output_event_log(event_log_sim_df,
                                          case_col = 'pseudoCaseID',
                                          start_state_dct = {'location_move': 'z.Waiting',
                                                             'bed_request' : 'none'}):

    """
    transforms the event log from the simulation into a standard format to calculate occupancy
    location move is based on bed_start, bed_end
    bed_request is based on bed_request and set as 'none' when patient is in requested bed

    Inputs
    ----------
    event_log_sim_df - simulated output of multiple runs in event log format
        ... case ID
        ... run number - TYPE_RUN#, where type based on configuration dictionary
        ... act_timestamp - time (datetime)
        ... activity - ward location
        ... act_type - status request made, bed start / end occupancy
        ... patient type

    case_ID (str) - column to indicate the spell ID

    Outputs
    ----------
    event_log_standard_df - simulated output of multiple runs in standard event log format
        ... case ID
        ... run number - TYPE_RUN#, where type based on configuration dictionary
        ... timstamp - time (datetime)
        ... activity - location_move, bed_request
        ... act_type - status request made, bed start / end occupancy
        ... patient type

    """

    # convert spell to string
    event_log_sim_df.dropna(subset=case_col, inplace=True)
    if np.issubdtype(event_log_sim_df[case_col].dtype, np.number):
        event_log_sim_df[case_col] = event_log_sim_df[case_col].astype(int).astype(str)

    col_ls = ['run_number','pseudoCaseID','patient_type','act_timestamp','act_type','activity']
    event_log_sim_df = event_log_sim_df[col_ls].rename(columns = {'act_timestamp' : 'timestamp'})

    mask = event_log_sim_df['act_type'].isin(['start_bed','discharge'])
    event_log_location_move_df = event_log_sim_df[mask]
    event_log_location_move_df['act_type'] = 'location_move'

    mask = event_log_sim_df['act_type'].isin(['request_bed','start_bed'])
    event_log_bed_request_df = event_log_sim_df[mask]

    mask = event_log_bed_request_df['act_type'].isin(['start_bed'])
    event_log_bed_request_df.loc[mask,'activity'] = 'none'
    event_log_bed_request_df.loc[~mask,'timestamp'] = event_log_bed_request_df.loc[~mask,'timestamp'] - dt.timedelta(seconds = 5)
    event_log_bed_request_df['act_type'] = 'bed_request'

    event_log_standard_df = pd.concat([event_log_bed_request_df,event_log_location_move_df]).sort_values(by = ['run_number',case_col,'timestamp'])

    # add default starting conditions onto the event log
    first_time_df = event_log_standard_df[[case_col, 'run_number', 'timestamp']].groupby(case_col).min()

    # get the first activity at minimum timestamp default alt condition
    for act_type in event_log_standard_df['act_type'].unique():
        first_act_default_df = first_time_df.copy().reset_index()
        first_act_default_df['act_type'] = act_type
        first_act_default_df['activity'] = start_state_dct.get(act_type, 'z. Not Set')
        event_log_standard_df = pd.concat([first_act_default_df, event_log_standard_df], axis=0)

    return(event_log_standard_df)


def calculate_sim_occupancy_by_state(event_log_standard_df,
                                     case_col = 'pseudoCaseID',
                                     state_fields_ls=None,
                                     disc_freq='3h',
                                     start_end_date_ls=["01/JAN/2001", "31/DEC/2099"],
                                     print_debug = False):

    """
    transforms the event log from teh simulation into a traditional format to calculate occupancy
    location move is based on bed_start, bed_end
    bed_request is based on bed_request and set as 'none' when patient is in requested bed

    Inputs
    ----------
    event_log_standard_df - simulated output of multiple runs in standard event log format
        ... case ID
        ... run number - TYPE_RUN#, where type based on configuration dictionary
        ... timstamp - time (datetime)
        ... activity - location_move, bed_request
        ... act_type - status request made, bed start / end occupancy
        ... patient type

    case_ID (str) - column to indicate the spell ID
    state_fields_ls - act_type categories and metadata fields to be translated to occupancy
                    - if none use all act_type categories
    disc_freq - regular frequency interval between snapshot times for output
    start_end_date_ls - start and end date of snapshot times for output - clipped to metadata
    print_debug (bool) - option to display messages to the console for debugging


    Outputs
    ----------
    spell_state_discrete_df - states of all cases by each category at discrete intervals
    state_occupancy_df - count of cases in each combination of states at discrete intervals

    """

    dt_run_start = dt.datetime.now()

    if print_debug:
        print('STARTED : OCCUPANCY CALCULATION', dt_run_start)

    # set the start and end dates
    dt_case_start = pd.to_datetime(start_end_date_ls[0])
    dt_case_end = pd.to_datetime(start_end_date_ls[1])

    dt_event_log_min = event_log_standard_df['timestamp'].min().date() - dt.timedelta(days=1)
    dt_event_log_max = event_log_standard_df['timestamp'].max().date() + dt.timedelta(days=1)

    dt_case_start = max(dt_event_log_min, dt_case_start.date())
    dt_case_end = min(dt_event_log_max, dt_case_end.date())

    dt_case_start = dt.datetime.combine(dt_case_start, dt.datetime.min.time())
    dt_case_end = dt.datetime.combine(dt_case_end, dt.datetime.min.time())

    # extract occupancy state fields
    if state_fields_ls is None:
        state_fields_ls = list(event_log_standard_df['act_type'].unique())

    # Just get the activities of interest
    event_log_standard_df.sort_values(by=['run_number', case_col, 'timestamp'], inplace=True)

    event_log_standard_df['pseudoCaseID'] = event_log_standard_df[case_col]

    # Get exploded states
    spell_state_df_ls = []
    for run in event_log_standard_df['run_number'].unique():
        mask = event_log_standard_df['run_number'].isin([run])
        spell_state_run_df = utevp.transform_event_based_to_state_based_data(event_log_standard_df[mask],
                                                                             case_id_col='pseudoCaseID', debug=False)
        spell_state_df_ls.append(spell_state_run_df)

    spell_state_df = pd.concat(spell_state_df_ls)

    # Get the states at discrete frequency
    spell_state_discrete_df = utevp.discretise_state_data(spell_state_df, freq=disc_freq).reset_index()

    # filter data for alignment
    mask = (spell_state_discrete_df['snapshot_timestamp'].between(dt_case_start, dt_case_end))
    col_ls = [x for x in spell_state_discrete_df if x not in ['timestamp', 'timestamp_end']]
    spell_state_discrete_df = spell_state_discrete_df[mask][col_ls]

    state_occupancy_df = spell_state_discrete_df.groupby(
        ['run_number', 'snapshot_timestamp'] + state_fields_ls).size()
    state_occupancy_df = state_occupancy_df.to_frame('count').reset_index()

    if print_debug:
        print('COMPLETED : OCCUPANCY CALCULATION', dt.datetime.now(),
              (dt.datetime.now() - dt_run_start).total_seconds())

    return (spell_state_discrete_df, state_occupancy_df)


# same output occupancy as csv
def save_occupancy_as_csv(occupancy_df, output_file, print_debug = False):

    """
    saves occupancy data frame as a csv file in the secret/output directory

    Inputs
    ----------
    occupancy_df - dataframe data to be saved
    output_file (str) - column to indicate the spell ID
    print_debug (bool) - option to display messages to the console for debugging


    Outputs
    ----------
    dataframe saved as csv file

    """


    wk_path = os.getcwd()
    output_path = os.path.join(wk_path, 'secret/output')

    output_filename = os.path.join(output_path, output_file)
    occupancy_df.to_csv(output_filename)

    if print_debug:
        print('COMPLETED : OCCUPANCY SAVED', output_filename)

def read_occupancy_from_csv(input_file,
                            date_col_ls = ['snapshot_timestamp'],
                            numeric_id_col_ls = ['run_number'],
                            print_debug=False):
    # get the paths
    wk_path = os.getcwd()
    data_path = os.path.join(wk_path, 'secret/output')

    # Load processed meta data for cath lab entries
    filename = os.path.join(data_path, input_file + '.csv')

    if not os.path.exists(filename):
        if print_debug:
            print('Occupancy file not found :', filename)
            return None

    occupancy_df = pd.read_csv(filename, index_col=0)

    time_col_ls = [x for x in date_col_ls if x in occupancy_df.columns]
    for col in time_col_ls:
        occupancy_df[col] = pd.to_datetime(occupancy_df[col], errors = 'coerce')


    str_int_col_ls = [x for x in numeric_id_col_ls if x in occupancy_df.columns]
    for col in str_int_col_ls:
        if pdtype.is_numeric_dtype(occupancy_df[col]):
            occupancy_df[col] = occupancy_df[col].map('{:.0f}'.format)

    if print_debug:
        print('Occupancy file read in', filename, occupancy_df.shape[0])

    return(occupancy_df)


def calculate_sim_occupancy(sim_event_log_df,
                            case_col = 'pseudoCaseID',
                            state_fields_ls = None,
                            disc_freq = '3h',
                            start_end_date_ls = ["01/JAN/2001", "31/DEC/2099"],
                            print_debug = False,
                            save_output_to_csv = True,
                            outputfile = 'output'):

    """
    calculates the occupancy (counts of permutations at given states) at discrete intervals between start and end time

    Inputs
    ----------
    event_log_sim_df - simulated output of multiple runs in event log format
        ... case ID
        ... run number - TYPE_RUN#, where type based on configuration dictionary
        ... act_timestamp - time (datetime)
        ... activity - ward location
        ... act_type - status request made, bed start / end occupancy
        ... patient type
    disc_freq - regular frequency interval between snapshot times for output
    start_end_date_ls - start and end date of snapshot times for output - clipped to metadata
    output_file (str) - column to indicate the spell ID
    print_debug (bool) - option to display messages to the console for debugging


    Outputs
    ----------
    spell_state_discrete_df - states of all cases by each category at discrete intervals
    state_occupancy_df - count of cases in each combination of states at discrete intervals

    """

    # transform the sim event log into a more traditional format
    event_log_df = transform_simulation_output_event_log(sim_event_log_df, case_col=case_col)

    # calculate simulation occupancy by state, also output state transitons
    spell_state_transition_df, state_occupancy_df = calculate_sim_occupancy_by_state(event_log_df,
                                                                          case_col=case_col,
                                                                          state_fields_ls=state_fields_ls,
                                                                          disc_freq=disc_freq,
                                                                          start_end_date_ls=start_end_date_ls ,
                                                                          print_debug=print_debug)

    if save_output_to_csv:
        outputfile = outputfile + '_occ.csv'
        save_occupancy_as_csv(state_occupancy_df,outputfile, print_debug=print_debug)

    return(spell_state_transition_df, state_occupancy_df)


def occupancy_across_runs(data_df,
                          activity_col,
                          act_type_ls = None,
                          disc_freq = '3h',
                          print_debug=False,
                          save_output_to_csv=True,
                          outputfile='output'):

    """
    calculates the occupancy count across set of runs at given intervals for a given activity

    Inputs
    ----------
    data_df - count of cases in each combination of states at discrete intervals
    activity - activity to be calculated (e.g - location moves)
    act_type_ls - actovity types to be included (e.g - list of wards), default is None which is all
    disc_freq - regular frequency interval between snapshot times for output
    output_file (str) - column to indicate the spell ID
    print_debug (bool) - option to display messages to the console for debugging


    Outputs
    ----------
    occupancy_run_df - counts at each discrete interval by ward

    """

    if act_type_ls is not None:
        mask = data_df[activity_col].isin(act_type_ls)
        data_df = data_df[mask]

    df_g = data_df[['snapshot_timestamp', 'run_number', 'count']].groupby(['snapshot_timestamp', 'run_number']).sum().reset_index()
    occupancy_run_df = df_g.pivot(index='snapshot_timestamp', columns='run_number', values='count')

    time_df = pd.date_range(df_g['snapshot_timestamp'].min(), df_g['snapshot_timestamp'].max(), freq=disc_freq)[:-1]
    time_df = time_df.to_frame(name='snapshot_timestamp')
    col_ls = list(df_g['run_number'].unique())

    occupancy_run_df = pd.concat([time_df, occupancy_run_df], axis=1)[col_ls].fillna(0).astype(int)
    occupancy_run_df.index.name = 'snapshot_timestamp'

    if save_output_to_csv:
        outputfile = outputfile + '_' + activity_col + '_run_occ.csv'
        save_occupancy_as_csv(occupancy_run_df,outputfile, print_debug=print_debug)

    return(occupancy_run_df)



# run the model with a defined or specified config file
if __name__ == '__main__':

    if len(sys.argv)<2:
        event_log_csv = 'fixed_schedule_set_A_runs' # default if parameter is not set
    else:
        event_log_csv = sys.argv[1]

    # get the paths
    wk_path = os.getcwd()
    data_path = os.path.join(wk_path, 'secret/output')
    output_path = os.path.join(wk_path, 'secret/output')


    event_log_filename = os.path.join(data_path, event_log_csv + '.csv')

    # data columns
    occ_config_dct = {
        'spell_col' : 'pseudoCaseID',
        'case_state_date_cut_off' : ["01/MAR/2024", "31/MAY/2024"],
        'disc_freq' : '1h',
        'occupancy_fields' : ['location_move','bed_request','patient_type']
    }

    # spell column identifier
    spell_col = occ_config_dct.get('spell_col','pseudoCaseID')

    # append the filename
    case_state_date_cut_off_ls = occ_config_dct.get('case_state_date_cut_off',["01/JAN/2001", "31/DEC/2099"])

    # case state extract metrics
    disc_freq = occ_config_dct.get('disc_freq','1H')

    # occupancy fields
    occupancy_fields_ls = occ_config_dct.get('occupancy_fields',None)

    # Load event log data
    event_log_df = pd.read_csv(event_log_filename, index_col=0)
    time_col_ls = [x for x in event_log_df.columns if 'act_timestamp' in x]
    for col in time_col_ls:
        event_log_df[col] = pd.to_datetime(event_log_df[col])

    spell_state_transition_df, state_occupancy_df = calculate_sim_occupancy(event_log_df,
                                                                            case_col=spell_col,
                                                                            state_fields_ls=occupancy_fields_ls,
                                                                            disc_freq=disc_freq,
                                                                            start_end_date_ls=case_state_date_cut_off_ls,
                                                                            print_debug=True,
                                                                            outputfile=event_log_csv,
                                                                            save_output_to_csv= True)

    all_occupancy_df = occupancy_across_runs(state_occupancy_df, 'location_move',
                                              print_debug = True,
                                              outputfile = event_log_csv + '_all',
                                              save_output_to_csv = True)

    ward_occupancy_df = occupancy_across_runs(state_occupancy_df, 'location_move',
                                              act_type_ls = ['jurgens_ward','marcos_ward','rich_ward'],
                                              print_debug = True,
                                              outputfile = event_log_csv + '_ward',
                                              save_output_to_csv = True)





