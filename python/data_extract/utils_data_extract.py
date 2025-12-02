import pandas as pd
import numpy as np
import json

import os
import datetime as dt
from sqlalchemy import create_engine, text
from event_log_pipeline import run_event_log_pipeline
# ---- Extensions to Event Log ----------


def explode_activity_type_to_state_columns(event_log_data):
    # --- Note this is a copy from analytics toolbox dev_1.0, could be imported ---#
    """Function that expands the activity column in the event log data
    into individual columnes for each activity type. The resulting dataset
    is a view of 'states' as a combination of values across all activity
    types in the event log, and each row in this transformed dataset
    effectively denotes the timepoint where a change in one (or more)
    activity columns has occured.

    Keyword arguments
    event_log_data (pd.DataFrame) -- pandas DataFrame of data in the 'event log format' as
        produced by the pathway-data export in
        https://infogitlab.hissdom/nuh/information-insight/activity-access/event-log-data-pipeline
    debug (bool) -- boolean toggle for debug prints as function executes (Default: False)

    Returns
    pandas DataFrame of 'state changes', each row represents an occurence where
        one or more activity_type states have changed.
    """
    # sort event log data to ensure data is sorted correctly for future steps
    event_log_data = event_log_data.sort_values('timestamp').reset_index(drop=True)
    # expand state columns
    exploded_event_log_data = (
        event_log_data
            .join(
            # iterate over each 'act_type' to generate separate columns
            [
                event_log_data.loc[
                    event_log_data.act_type == act_type, 'activity'
                ].rename(act_type) for act_type in event_log_data.act_type.unique()
            ]
        )
    )

    exploded_event_log_data.update(exploded_event_log_data.groupby('pseudoCaseID').ffill())

    return exploded_event_log_data


def translate_home_today_as_msft(data_df, remove_others=True):
    """
    Function to translate Home Today starting with Yes or Confirmes as MSFT flags = Yes or No
    Depending on the starting string

    Parameters:
    data_df (pd.Dataframe) : event log data
    remove_others (boolean) default = True : remove non processed home today flag
    ----------
    """

    status_dct = {'Yes': 'MSFT_Yes', 'Confirmed': 'MSFT_Yes', 'No': 'MSFT_No'}

    for value, status in status_dct.items():
        mask = (data_df['act_type'] == 'home_today_change') & (data_df['activity'].str.startswith(value))
        data_df.loc[mask, 'activity'] = status

        # option to keep other Home Today observations - such as maybe and tommorow
        if remove_others:
            mask = ~(data_df['act_type'] == 'home_today_change')
            data_df = data_df[mask]


def combined_home_today_as_msft(data_df, remove_others=True, purge_changed_status=True):
    """
    Function to combine Home Today and Confirmed MSFT? Flags - Yes if Either is True

    Parameters:
    data_df (pd.Dataframe) : event log data
    remove_others (boolean) default = True : remove non processed home today flag
    purge_changed_status (boolean) default = True : purge to only give where status has changed
    ----------
    """

    msft_col_ls = ['home_today_change', 'msft_status_change']
    comb_col = 'msft_home_today_status_change'
    msft_Y = 'MSFT_Yes'
    msft_N = 'MSFT_No'

    # Get the event log only containing msft_home_today or msft_change
    mask = data_df['act_type'].isin(msft_col_ls)
    data_sub_df = data_df[mask].copy()

    # Translate the tranlate_home today into msft_yes or msft_no
    translate_home_today_as_msft(data_sub_df, remove_others)

    # Explode the states out - select combined Yes if either are defined as True
    data_exp_df = explode_activity_type_to_state_columns(data_sub_df)
    data_exp_df[comb_col] = data_exp_df[msft_col_ls].isin([msft_Y]).any(axis=1).map({True: msft_Y, False: msft_N})

    # Refine columns so they are back in the same format as the event log
    col_ls = [x for x in data_df.columns if x not in ['activity', 'act_type']] + [comb_col]
    data_exp_df = data_exp_df[col_ls]
    data_exp_df['act_type'] = comb_col
    data_exp_df.rename(columns={comb_col: 'activity'}, inplace=True)

    if purge_changed_status:
        data_exp_df = purge_and_sort_event_log_only_with_changed_status(data_exp_df)

    return data_exp_df

def addstartingstates(event_df, default_start_dct, index_col_ls=['caseID', 'pseudoCaseID'], time_col=['timestamp']):
    """
    Function to return copy of event log pre-fix starting conditions onto event log at the earliest timestamp for a case

    Parameters:
    data_df (pd.Dataframe) : event log data
    default_start_dct (dict) : dictionary of act_type and initial activity value e.g. MSFT : MSFT_No
    ----------
    Returns:
    data_df (pd.Dataframe) : event log data with starting states added
    """

    # get minimum timestamp per case
    initial_df = event_df[index_col_ls + time_col].groupby(index_col_ls).min().reset_index()

    starting_df_ls = [event_df]

    # go through dictionary create a 'starting' dataframe of spell, min timetamp, act_type, initial activity
    for act_type, activity in default_start_dct.items():
        starting_df = initial_df.copy()
        starting_df['activity'] = activity
        starting_df['act_type'] = act_type
        starting_df_ls.append(starting_df)

    # concatenate the 'starting' dataframes with the initial event log
    event_inc_starting = pd.concat(starting_df_ls)

    return event_inc_starting


def event_log_only_with_changed_status(
        event_log_data, spell_col='caseID', time_col='timestamp', val_col='activity', type_col='act_type'
):
    """
    Function to return event log with only changes in change (derived for MFST)
    NOTE this is included in event log version 1.0, moved here for use in analysis

    Takes in a subset of event log (given activity type), makes a copy, sorts by spell and timestamp
    Creates a mask for rows where the spell or values is different
    Returns the data frame with only masked values
    i.e removing rows for same spell where values is the same

    Parameters
    ----------
    event_log_data (pd.DataFrame) -- dataframe with a subset of event log for a given activity type
    spell_col (str) -- column containing the spell ID - default : 'caseID'
    time_col (str) -- column containing the timestamp- default : 'timestamp'
    type_col (str) -- column containing the activity status - default : 'act_type'
    val_col (str) -- column containing the value - default : 'activity'

    Returns
    ----------
    data (pd.DataFrame) -- subset of event log (given activity type) with only changes in value
    """

    # Drop NA values
    data = event_log_data.copy().dropna(subset=[time_col])

    if type_col is None:
        data[type_col] = 'activity'

    # Sort by spell and then by time
    data.sort_values(by=[spell_col, type_col, time_col], inplace=True)

    # Mask so only have entries with a spell or values change to the previous entry
    mask_spell_change = ~(data[spell_col].eq(data[spell_col].shift(1)))
    mask_type_change = ~(data[type_col].eq(data[type_col].shift(1)))
    mask_val_change = ~(data[val_col].eq(data[val_col].shift(1)))
    mask = mask_spell_change | mask_type_change | mask_val_change
    data = data[mask]

    # Return the dataframe contain only entries with a spell or values change
    return data


def purge_and_sort_event_log_only_with_changed_status(
        event_log_data, spell_col='caseID', time_col='timestamp', val_col='activity', type_col='act_type'
):
    """
    Function gives a full purge of the event log removing all repeated values - added for process mapping

    Parameters
    ----------
    event_log_data (pd.DataFrame) -- dataframe with a subset of event log for a given activity type
    spell_col (str) -- column containing the spell ID - default : 'caseID'
    time_col (str) -- column containing the timestamp- default : 'timestamp'
    type_col (str) -- column containing the activity status - default : 'act_type'
    val_col (str) -- column containing the value - default : 'activity'

    Returns
    ----------
    data (pd.DataFrame) -- subset of event log (given activity type) with only changes in value
    """

    col_ls = event_log_data.columns

    if type_col not in event_log_data:
        event_log_data[type_col] = 'type'

    event_log_data.sort_values(by=[spell_col, type_col, time_col], inplace=True)
    data = event_log_only_with_changed_status(event_log_data,
                                              spell_col=spell_col, time_col=time_col,
                                              type_col=type_col, val_col=val_col)
    data.sort_values(by=[spell_col, time_col], inplace=True)

    # Return the dataframe contain only entries with a spell or values change
    return data[col_ls]


def remove_short_event_stays(event_log_data_df, act_type_ls=['location_move'], time_limit_min=15,
                             spell_col='caseID', time_col='timestamp', debug=True):
    """
    Function that removes events where state is only held for under a given time
    The intention is to remove errors where a wrong value is entered then quickly rectified

    Parameters
    ----------
    event_log_data_df (pd.DataFrame) -- dataframe with a subset of event log for a given activity type
    act_type_ls (str list) -- list of activity types to purge the data over
    time_limit_min (int) -- time in minutes where beyond this a state held beyond this time is valid
    spell_col (str) -- column containing the spell ID - default : 'caseID'
    time_col (str) -- column containing the timestamp - default : 'timestamp'
    debug (bool) -- whether to print information regarding size of data frame as removed


    Returns
    ----------
    event_log_data_trimmed_df (pd.DataFrame) -- dataframe with short states removed
    """
    event_log_col_ls = list(event_log_data_df.columns)

    for act_type in act_type_ls:

        if act_type in event_log_data_df['act_type'].unique():

            if debug:
                pre_cut_len = len(event_log_data_df)
                pre_cut_spells = event_log_data_df[spell_col].nunique()

            # get the event log entries for the activity type and sort them
            mask_type = event_log_data_df['act_type'].isin([act_type])
            event_log_type_df = event_log_data_df[mask_type].copy().sort_values(by=[spell_col, time_col]).copy()

            # get whether moves onto a new spell
            same_spell_mask = (event_log_type_df[spell_col] == event_log_type_df[spell_col].shift(-1))

            # get hours in the previous state
            event_log_type_df['hours_in_state'] = event_log_type_df[time_col].shift(-1) - event_log_type_df[time_col]
            event_log_type_df['hours_in_state'] = event_log_type_df['hours_in_state'].apply(
                lambda x: x.total_seconds() / 3600)

            # filter entries where state is less than treshold accounting for moving onto a new spell
            mask_long_stay = (event_log_type_df['hours_in_state'] > (time_limit_min / 60))
            mask = mask_long_stay | (~same_spell_mask)
            event_log_type_df = event_log_type_df[mask][event_log_col_ls]

            # join the event log with the activity removed - with the pruned activity put back in
            event_log_data_df = pd.concat([event_log_data_df[~mask_type], event_log_type_df]).sort_values(
                by=[spell_col, time_col])

            if debug:
                post_cut_len = len(event_log_data_df)
                post_cut_spells = event_log_data_df[spell_col].nunique()
                print(act_type, pre_cut_len, post_cut_len, pre_cut_len - post_cut_len,
                      pre_cut_spells, post_cut_spells, pre_cut_spells - post_cut_spells)

    # sort the event log back again
    event_log_data_trimmed_df = event_log_data_df.sort_values(by=[spell_col, time_col])
    return (event_log_data_trimmed_df)


def days_since_patient_spell(meta_data_df,
                             spell_col='caseID', patient_col='DIM_PATIENT_ID',
                             end_time_col='discharge_timestamp', next_time_col='admission_timestamp', basis='next'
                             ):
    """
    Function calculates the time last/next readmission

    Parameters
    ----------
    event_log_data (pd.DataFrame) -- dataframe with a subset of event log for a given activity type
    spell_col (str) -- column containing the spell ID - default : 'caseID'
    patient_col (str) -- column containing the patient ID - default : 'DIM_PATIENT_ID'
    end_time_col (str) -- column containing the end time of the current spell : 'discharge_timestamp'
    next_time_col (str) -- column containing the time associated with the next/past spell : 'admission_timestamp'
    basis (str) -- 'next' looking at time until the following spell, 'prev' (or anything else) time since the past spell
    note on combinations
        - basis = next; end_time_col = discharge_timestamp, next_time_col = admission_timestamp (time from discharge until next admission)
        - basis = prev; end_time_col = admission_timestamp, next_time_col = discharge__timestamp (time from admission since last discharge)

    Returns
    ----------
    data (pd.DataFrame) -- dataframe with spell col and days (until next admssion or since last discharge)
    """

    col_ls = [spell_col, patient_col, end_time_col, next_time_col]

    df = meta_data_df[col_ls].copy()
    df.sort_values(by=[patient_col, end_time_col], inplace=True)

    if basis == 'next':
        d_shift = -1
    else:
        d_shift = 1

    for col in [patient_col, next_time_col]:
        df[col + '_p'] = df[col].shift(d_shift)

    df['same_patient'] = (df[patient_col] == df[patient_col + '_p'])

    df['readmission_days_' + basis] = df.apply(lambda x: abs((x[end_time_col]
                                                              - x[next_time_col + '_p']).days) if x[
        'same_patient'] else np.nan, axis=1)

    df = df[[spell_col, 'readmission_days_' + basis]]

    return (df)


def sql_with_params_from_file_to_dataframe(query, db_connection, query_params=None):
    """
    Function that reads SQL query from file, inserts query_parameters, and executes query
    storing results in a pandas DataFrame

    Parameters
    ----------
    query - read in sql query
    db_connection (sqlalchemy.engine or sqlalchemy.engine.connection) -- sqlalchemy object
    query_params (dict) -- dictionary of SQl query placeholders and values to use (default: None)

    Returns
    ----------
    pandas DataFrame of executed query
    """

    # replace query parameters
    if query_params is not None:
        for placeholder, value in query_params.items():
            query = str.replace(query, placeholder, value)

    # execute query
    with db_connection.connect() as conn:
        query_execute = conn.execute(text(query))
        query_df = pd.DataFrame(query_execute.fetchall())
    return query_df


def run_sql_query(
        sql_query: str, server: str, db: str, index_col: str = None,
        flavour: str = 'mssql+pyodbc', driver: str = 'SQL Server',
        query_from_file: bool = False, file_encoding: str = 'utf-8', debug=True
) -> pd.DataFrame:
    """Function that executes an SQL query and returns the result as a pandas DataFrame.

    Connection established using sqlalchemy.create_engine() and query run using
    pd.read_sql_query().

    Parameters
    ------
    sql_query (str) -- SQL query to execute or file path to file containing SQL file
        if query_from_file is True.
    server (str) -- SQL server name to connect to.
    db (str) -- data base name to query.
    index_col (str or None) -- column name in the result set to use as
        DataFrame index (if provided, default: None).
    flavour (str) -- sqlalchemy connection string flavour to use (default: 'mssql+pyodbc').
    driver (str) -- SQL driver to use (default: 'SQL Server').
    query_from_file (bool) -- boolean toggle whether sql_query should be read from a file.
        If True, sql_query should be the filepath containing the SQL query (default: False).
    file_encoding (str) -- file encoding if query_from_file is True (default: 'utf-8').
    debug (bool) -- whether to print query being ran
    Returns
    ------
        pandas DataFrame of SQL query results
    """
    if query_from_file:
        if debug:
            print('RUNNING SQL QUERY', sql_query, dt.datetime.now())

        # read query from file
        with open(sql_query, 'r', encoding=file_encoding) as sql_file:
            sql_query = sql_file.read()
        sql_file.close()

    # create connection to TED
    db_eng = create_engine(f"{flavour}://@{server}/{db}?driver={driver}", echo=False)
    # execute query
    #df = pd.read_sql_query(sql_query, db_eng) #here
    df = sql_with_params_from_file_to_dataframe(sql_query, db_eng)

    # dispose of / close the database connection after use
    db_eng.dispose()

    print('EXTRACTED DATA', df.shape, dt.datetime.now())

    if index_col is not None:
        # if specified, set index column
        return df.set_index(index_col)
    else:
        return df

def load_data_sql_or_file(load_config_dct: dict, server='NUH', db='TEDREADER',
                          cols_as_int_string_ls=None):
    """Function that executes an SQL query and returns the result as a pandas DataFrame.

    Connection established using sqlalchemy.create_engine() and query run using
    pd.read_sql_query().

    Parameters
    ------
    load_config_dct -- dictionary containing load configuration
                        -- from_csv
                        -- export_parent_dir / export_fp
                        -- sql_fp
                        -- index_col
    server (str) -- SQL server name to connect to.
    db (str) -- data base name to query.
    Returns
    ------
        pandas DataFrame of SQL query results
    """

    load_from_csv = load_config_dct.get('from_csv', False)
    save_to_csv = load_config_dct.get('save_to_csv', False)
    index_col = load_config_dct.get('index_col', None)

    if load_from_csv:
        file_path = os.path.join(load_config_dct.get('export_parent_dir'), load_config_dct.get('export_fp'))
        data_df = pd.read_csv(file_path)

        if index_col is not None:
            data_df = data_df.set_index(index_col, drop=True)

        time_col_ls = [x for x in data_df.columns if ('DTTM' in x) | ('timestamp' in x)]
        for col in time_col_ls:
            data_df[col] = pd.to_datetime(data_df[col])

    else:
        sql_query = load_config_dct.get('sql_fp')

        data_df = run_sql_query(
            sql_query,
            server=server,
            db=db,
            index_col=index_col,
            query_from_file=True)

        if save_to_csv:
            file_path = os.path.join(load_config_dct.get('export_parent_dir'), load_config_dct.get('export_fp'))
            data_df.to_csv(file_path, index=(index_col is not None))

    if cols_as_int_string_ls is not None:
        for col in cols_as_int_string_ls:
            if col in data_df.columns:
                if np.issubdtype(data_df[col].dtype, np.number):
                    data_df[col] = data_df[col].astype(int).astype(str)

    return data_df


def merge_ssu_onto_metadata(
        event_log_metadata: pd.DataFrame, ssu_data: pd.DataFrame
) -> pd.DataFrame:
    """Function to join Site Service Unit (SSU) data onto event log metadata.

    Merges WARD_GROUP and WARD_SITE information to admitting and discharging ward info.

    Parameters
    ------
    event_log_metadata (pd.DataFrame) -- pandas DataFrame of event log metadata output.
    ssu_data (pd.DataFrame) -- pandas DataFrame of Site Service Unit (SSU) data.

    Returns
    ------
        pandas DataFrame of event log metadata with four new columns for admitting ward group
            and ward site, as well as discharging ward group and ward site
    """
    # merge ssu ward group information onto metadata
    return (
        event_log_metadata
            # join against admitting and discharging ward codes
            .join(
            ssu_data.rename(
                columns={
                    'WARD_GROUP': 'ADM_WARD_GROUP',
                    'DIRECTORATE': 'ADM_WARD_DIVISION',
                    'WARD_SITE': 'ADM_WARD_SITE'
                }
            ),
            on='ADM_WARD_CODE'
        )
            .join(
            ssu_data.rename(
                columns={
                    'WARD_GROUP': 'DIS_WARD_GROUP',
                    'DIRECTORATE': 'DIS_WARD_DIVISION',
                    'WARD_SITE': 'DIS_WARD_SITE'
                }
            ),
            on='DIS_WARD_CODE'
        )
    )


def load_event_log_data_from_csv(event_data_file=None, metadata_file=None):
    """Function to load previously generated event log pipeline exports from CSV

    Keyword arguments
    event_data_file (str or None) -- file path to event log pathway data export (default: None)
    metadata_file (str or None) -- file path to event log metadata export (default: None)

    Returns
    dictionary of pd.DataFrames of loaded pathway and/or metadata. Dictionary will always
        have components 'event_data' and 'metadata' but contents may be None.
    """
    # initialise query data container
    query_results_dct = {}

    # read events data
    if event_data_file is not None:
        query_results_dct['event_data'] = pd.read_csv(
            event_data_file,
            parse_dates=['timestamp'],
            dtype={'caseID': str, 'pseudoCaseID': str}
        )

    # read metadata
    if metadata_file is not None:
        query_results_dct['metadata'] = pd.read_csv(
            metadata_file,
            parse_dates=['ADMIT_DTTM', 'DISCH_DTTM'],
            dtype={'caseID': str, 'pseudoCaseID': str}
        )

    return query_results_dct


def load_event_log_data(event_log_params: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Function to retrieve event log pipeline data, either from CSV or from source

    event_log_params should contain:
    {
        # boolean toggle whether to read event log data from CSV
        'from_csv': <bool>,
        # file paths for CSVs to import (event and metadata)
        'ev_fp': <str>,
        'meta_fp': <str>,
        # if event log should be run from source, provide event log
        # parameter set here, see event log documentation for details
        'evlog_params': <dict>
    }

    Parameters
    ------
    event_log_params (dict) -- dictionary of parameters

    Returns
    ----
        tuple of two pandas DataFrames including:
        - event log metadata
        - event log event data
    """
    if event_log_params.get('from_csv', False):
        # read previous exports
        res = load_event_log_data_from_csv(
            f"{event_log_params.get('ev_export_parent_dir')}/{event_log_params.get('ev_fp')}",
            f"{event_log_params.get('ev_export_parent_dir')}/{event_log_params.get('meta_fp')}"
        )
    else:
        # run event log pipeline
        res = run_event_log_pipeline(**event_log_params.get('evlog_params'))

    # type specialty code columns to str
    res['metadata'].loc[
    :, ['ADM_SPECIALTY_CODE', 'DISCH_SPECIALTY_CODE']
    ] = res['metadata'].loc[
        :, ['ADM_SPECIALTY_CODE', 'DISCH_SPECIALTY_CODE']
        ].astype(str).copy()

    return res['event_data'], res['metadata']


def merge_ssu_onto_metadata(
        event_log_metadata: pd.DataFrame, ssu_data: pd.DataFrame
) -> pd.DataFrame:
    """Function to join Site Service Unit (SSU) data onto event log metadata.

    Merges WARD_GROUP and WARD_SITE information to admitting and discharging ward info.

    Parameters
    ------
    event_log_metadata (pd.DataFrame) -- pandas DataFrame of event log metadata output.
    ssu_data (pd.DataFrame) -- pandas DataFrame of Site Service Unit (SSU) data.

    Returns
    ------
        pandas DataFrame of event log metadata with four new columns for admitting ward group
            and ward site, as well as discharging ward group and ward site
    """
    # merge ssu ward group information onto metadata
    return (
        event_log_metadata
            # join against admitting and discharging ward codes
            .join(
            ssu_data.rename(
                columns={
                    'WARD_GROUP': 'ADM_WARD_GROUP',
                    'DIRECTORATE': 'ADM_WARD_DIVISION',
                    'WARD_SITE': 'ADM_WARD_SITE'
                }
            ),
            on='ADM_WARD_CODE'
        )
            .join(
            ssu_data.rename(
                columns={
                    'WARD_GROUP': 'DIS_WARD_GROUP',
                    'DIRECTORATE': 'DIS_WARD_DIVISION',
                    'WARD_SITE': 'DIS_WARD_SITE'
                }
            ),
            on='DIS_WARD_CODE'
        )
    )

def parse_data_definitions_from_json(
        param_set: dict, definitions_block_name: str = 'data_definitions', file_encoding: str = 'utf-8'
) -> dict:
    """
    Function to load data definitions from separate JSON and merge into global parameter set.

    This assumes that params_set contains a dictionary item with the name <definitions_block_name>
    and key-value pairs pointing to data definitions defined in separate JSON files. Each of these
    is parsed, the external JSON content loaded and merged into param_set.

    BEFORE loading/merging:
    param_set = {
        <...>,
        'data_definitions': {
            'first_definition_name': <path to definition JSON>,
            'second_definition_name': <path to definition JSON>,
            <...>
        },
        <...>

    }

    AFTER loading/merging:
    param_set = {
        <...>,
        'data_definitions': {
            'first_definition_name': {
                <JSON contents>
            },
            'second_definition_name': {
                <JSON contents>
            },
            <...>
        },
        <...>

    }

    Parameters
    ------
    param_set (dict) -- global parameter set containing a block of data definition paths.
    definitions_block_name (str) -- key name in param_set that holds data definition
        JSON paths (default: 'data_definitions').
    file_encoding (str) -- file encoding to read file if query_from_file is True (default: 'utf-8').

    Returns
    ------
        updated dictionary param_set where the data definition section has been
        replaced by the contents of each
    """
    for key, item in param_set.get(definitions_block_name, []).items():
        with open(item, 'r', encoding=file_encoding) as json_definition_file:
            data_definition = json.load(json_definition_file)
        json_definition_file.close()
        param_set[definitions_block_name][key] = data_definition

        date_sub_key_ls = [x for x in list(data_definition.keys()) if 'date' in x]

        # convert plot cutoff date strings to pandas Timestamps
        for date_sub_key in date_sub_key_ls:
            param_set[definitions_block_name][key][date_sub_key] = [
                pd.Timestamp(date_str) for date_str in param_set[definitions_block_name][key].get(date_sub_key)
            ]

    return param_set


def load_global_params_from_json(
        json_file_path: str, parse_data_definitions: bool = True,
        definitions_block_name: str = 'data_definitions',
        file_encoding: str = 'utf-8'
) -> dict:
    """
    Parameters
    ------
    json_file_path (str) -- path to JSON file containing global parameter set.
    parse_data_definitions (bool) -- boolean toggle whether to parse additional
        data definition sets (default:True).
    definitions_block_name (str) -- key name in param_set that holds data definition
        JSON paths (default: 'data_definitions') if parse_data_definitions is True.
    file_encoding (str) -- file encoding to use if query_from_file is True (default: 'utf-8').

    Returns
    ------
        updated dictionary param_set where the data definition section has been
        replaced by the contents of each
    """
    with open(json_file_path, 'r', encoding=file_encoding) as json_file:
        params = json.load(json_file)
    json_file.close()

    if parse_data_definitions:
        params = parse_data_definitions_from_json(params, definitions_block_name, file_encoding)

    return params

