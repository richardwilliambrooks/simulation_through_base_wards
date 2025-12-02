"""
Module for data transformation and pre-processing of event log data.

Taken from Activity, Access and Forecasting Analytics Toolbox v1.2.1

Functions
- explode_activity_type_to_state_columns
- add_state_start_end_timestamps
- handle_exits_and_chain_ends
- transform_event_based_to_state_based_data
- discretise_state_data
"""
import pandas as pd
import numpy as np


def explode_activity_type_to_state_columns(event_log_data, debug=False):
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
                ] .rename(act_type) for act_type in event_log_data.act_type.unique()
            ]
        )
    )

    if debug:
        print('Preview print (pseudoCaseID as index to facilitate distinction of case-wise groups)')
        print(exploded_event_log_data.set_index('pseudoCaseID').head(10))

    # group-wise (i.e. for each ID), forward-fill blanks (NaN) in each 'state column' to get a
    # complete snapshot across all event timestamps where one of the states change
    exploded_event_log_data.update(exploded_event_log_data.groupby('pseudoCaseID').ffill())

    if debug:
        print('Preview print (pseudoCaseID as index to facilitate distinction of case-wise groups)')
        print(exploded_event_log_data.set_index('pseudoCaseID').head(10))

    return exploded_event_log_data


def add_state_start_end_timestamps(
    single_timestamp_state_data, case_id_col='pseudoCaseID', debug=False
):
    """Function that converts 'state change' dataset with single timestamp column
    into one that has explicit start and end timestamps for each 'state change' in
    dedicated columns

    Keyword arguments
    single_timestamp_state_data (pd.DataFrame) -- pandas DataFrame of 'state change' data,
        i.e. event log data exploded into state columns for each activity type
    case_id_col (str) -- column to group each case by when defining start and end timestamps
        (default: pseudoCaseID)
    debug (bool) -- boolean toggle for debug prints as function executes (Default: False)

    Returns
    pandas DataFrame of 'states' with explicit start and end timepoints for each state change
    """
    # group-wise convert single timestamp column to start and end timestamps
    start_end_timestamp_state_data = single_timestamp_state_data.join(
        single_timestamp_state_data.groupby(case_id_col).timestamp.shift(-1),
        rsuffix='_end'
    )

    # drop no longer needed columns
    start_end_timestamp_state_data.drop(['activity', 'act_type'], axis=1, inplace=True)

    if debug:
        print('Preview print (pseudoCaseID as index to facilitate distinction of case-wise groups)')
        print(start_end_timestamp_state_data.set_index('pseudoCaseID').head(10))

    return start_end_timestamp_state_data


def handle_exits_and_chain_ends(state_data, debug=False):
    """Function that handles EXIT events and 'chain ends' and fills in missing timestamps

    Transforming state data from a single timestamp column into start and end timestamps
    causes the last event in each 'chain' (i.e. list of events by identifies, e.g. spell ID)
    to miss a timestamp when the event ended.

    This is primarily the case for discharges ('EXIT' location moves), as well as any ongoing
    spells where the patient is likely still in hospital at the time the event data cuts off.
    These situations are handled in two ways:
    - 'EXIT events' are handled in a way that sets the end timestamp to be equal to the
        start timestamp (i.e. the discharge timestamp) - the 'discharge state' therefore has
        a duration of 0. For edge cases where events occur after the actual discharge event,
        the same approach is applied, i.e. the event duration in this case is also 0
    - 'non-EXIT events', i.e. events that are the last in a chain but do not revolve around
        discharge or have occurred after a patient's discharge will be filled in using the
        maximum timestamp present in the data to fill the blanks.

    Keyword arguments
    state_data (pd.DataFrame) -- pandas DataFrame of state-based data with start and end
        timestamps, but with 'open-ended' chains
    debug (bool) -- boolean toggle for debug prints as function executes (Default: False)

    Returns
        pandas DataFrame of state-based data with the 'chain ends' filled in.
    """

    # Overwrite NaT for rows around 'EXIT' events with the corresponding start timestamp
    state_data.loc[
        (state_data.timestamp_end.isnull()) & (state_data.location_move == 'EXIT'),
        'timestamp_end'
    ] = state_data.loc[
        (state_data.timestamp_end.isnull()) & (state_data.location_move == 'EXIT'),
        'timestamp'
    ]

    # Overwrite 'non-EXIT' event NaT with respective start timestamps
    state_data.loc[
        state_data.timestamp_end.isnull(), 'timestamp_end'
    ] = state_data.timestamp_end.max()

    # debug print
    if debug:
        print(f'{state_data.isnull().sum().timestamp_end} nulls remain')

    return state_data


def transform_event_based_to_state_based_data(
    event_log_data, case_id_col='pseudoCaseID',
    debug=False
):
    """Function that transforms event log data into 'state-based data'

    Transformation steps:
    - activity and act_type columns are 'exploded' to have a 'state column' for each act_type
        (i.e. for each type of state that can change over the course of a patient's journey).
        Each 'state' effectively represents a combination of 'activity type attributes'
    - single timestamp column of 'states' is then further transformed to fill in start
        and end times for each 'state'

    The resulting data shape will make it easier to filter patients for a chosen combinatin
    of 'states' (e.g. 'on Ward X, MSFT Yes, COVID No, ...')

    Keyword arguments
    event_log_data (pd.DataFrame) -- pandas DataFrame of data in the 'event log format' as
        produced by the pathway-data export in
        https://infogitlab.hissdom/nuh/information-insight/activity-access/event-log-data-pipeline
    case_id_col (str) -- column to group each case by when defining start and end timestamps
        (default: pseudoCaseID)
    debug (bool) -- boolean toggle for debug prints as function executes (Default: False)

    Returns
    pandas DataFrame of 'state-based' dataset.
    """
    # expand event log activity columns into 'state columns'
    state_change_data = explode_activity_type_to_state_columns(event_log_data, debug)

    # convert single timestamp column of states into explicit start and end points
    state_based_data = add_state_start_end_timestamps(state_change_data, case_id_col, debug)

    # handle EXIT and other 'last events in chain'
    state_based_data = handle_exits_and_chain_ends(state_based_data, debug)

    # reorder columns for legibility
    head_columns = [col for col in state_based_data.columns if 'ID' in col or 'timestamp' in col]
    column_order = head_columns + state_based_data.columns.difference(head_columns).to_list()

    if debug:
        print('Preview print (pseudoCaseID as index to facilitate distinction of case-wise groups)')
        print(state_based_data[column_order].set_index('pseudoCaseID').head(10))

    return state_based_data[column_order]


def discretise_state_data(
    state_data, freq='1h', discretised_index_name='snapshot_timestamp',
    disc_start=None, disc_end=None
):
    """Function that takes state-base data with start and end timestamps of 'states' and
    discretises them into a 'snapshot style' dataset of a chosen frequency.

    Keyword arguments
    state_data (pd.DataFrame) -- pandas DataFrame of state-based data with start and end timestamps
        for each state
    freq (str) -- Frequency to discretise state-based data into. (Default: '12H'). See here for
        list of frequency aliases:
        https://pandas.pydata.org/docs/user_guide/timeseries.html#timeseries-offset-aliases
    discretised_index_name (str) -- index name for discretised DataFrame index
        (Default: 'snapshot_timestamp')
    disc_start (datetime.datetime, pd.timestamp, or None) -- start timestamp to 'clip' discretised
        data. If None, minimum timestamp in state_data is used (Default: None)
    disc_end (datetime.datetime, pd.timestamp, or None) -- end timestamp to 'clip' discretised data.
        If None, maximum timestamp_end in state_data is used (Default: None)
    Returns
        pandas DataFrame of discrete 'snapshot style' state data
    """
    # create interval for discretisation using min and max timestamps in the data
    # and the chosen frequency
    discretisation_interval = pd.date_range(
        start=state_data.timestamp.min().floor('d'),
        end=state_data.timestamp_end.max().ceil('d'),
        freq=freq
    ).to_frame()

    # generate indexers where the discrete time stamps intersect with state data
    i, j = np.where(
        (discretisation_interval.values >= state_data.timestamp.values) & \
        (discretisation_interval.values <= state_data.timestamp_end.values)
    )

    # join state data onto discretised time series as per the matched indexes
    discretised_state_data = pd.concat([
        discretisation_interval.iloc[i, :].reset_index(drop=True),
        state_data.iloc[j, :].reset_index(drop=True)
    ], axis=1)
    # fill in any gaps where there is no data that intersects with discretisation steps
    discretised_state_data = pd.concat(
        [
            discretised_state_data,
            discretisation_interval[~np.in1d(np.arange(len(discretisation_interval)), np.unique(i))]
        ],
        ignore_index=True, sort=False
    )

    # set index name and sort before retunring
    discretised_state_data = (
        discretised_state_data
        .set_index(0)
        .rename_axis(discretised_index_name)
        .sort_index()
    )

    # trim according to start and end dates (if specified)
    if disc_start is not None:
        discretised_state_data = discretised_state_data.loc[
            discretised_state_data.index >= disc_start
        ].copy()
    if disc_end is not None:
        discretised_state_data = discretised_state_data.loc[
            discretised_state_data.index <= disc_end
        ].copy()

    return discretised_state_data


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

def explode_ward_moves_los(data_df, spell_col = 'caseID',time_col = 'timestamp'):

    """
    Function to provide ward arrival time, then wide list of locations and moves

    Parameters
    ----------
    event_log_data (pd.DataFrame) -- dataframe with a subset of event log with activity and los
    spell_col (str) -- column containing the spell ID - default : 'caseID'
    time_col (str) -- column containing the timestamp- default : 'timestamp'

    Returns
    ----------
    rec (pd.DataFrame) -- wide dataframe of arrival timestamp, then duration on each ward
    """

    event_log_data_df = data_df.sort_values(time_col).reset_index(drop=True)
    rec = {
        spell_col: event_log_data_df.loc[0, spell_col],
        "arrival_timestamp": event_log_data_df.loc[0, time_col],
    }
    for i, row in enumerate(data_df.itertuples(index=False), start=1):
        rec[f"ward_name_{i}"] = row.activity
        rec[f"ward_los_{i}"] = row.los
    return rec
