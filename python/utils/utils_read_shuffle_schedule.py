import pandas as pd
import numpy as np
import datetime as dt
import random as rd

pd.options.mode.copy_on_write = True


def sim_include_warm_patients(p_schedule_df):
    """ takes in patient arrival schedule and adapts it based on simulation time to account for warm start
        for patients that have a negative arrival time but a positive final departure
        set the arrival time to zero
        consider where patients are within the wards
        remove pathways and durations from the list of previous wards
        set the duration on the current ward based on time already spent
    """

    p_schedule_df['sim_time_location'] = p_schedule_df['pathway_duration'].apply(lambda x: np.cumsum(x)) \
                                         + p_schedule_df['sim_arrival_time']
    p_schedule_df['sim_time_location'] = p_schedule_df.apply(lambda x: ([x['sim_arrival_time']]
                                                                        + list(x['sim_time_location'])), axis=1)

    mask_post_start = p_schedule_df['sim_time_location'].apply(lambda x: max(x)) > 0
    p_schedule_df = p_schedule_df[mask_post_start]

    warm_patient_mask = p_schedule_df['sim_arrival_time'] < 0
    p_schedule_df.loc[warm_patient_mask, 'sim_arrival_time'] = 0

    p_schedule_df.loc[warm_patient_mask, 'pathway_duration'] = p_schedule_df[warm_patient_mask][
        'sim_time_location'].apply(
        lambda ls: [x for x in ls if x > 0])

    p_schedule_df['pathway_length'] = p_schedule_df['pathway_duration'].apply(lambda ls: len(ls))
    p_schedule_df.loc[warm_patient_mask, 'pathway'] = p_schedule_df[warm_patient_mask].apply(
        lambda x: x['pathway'][-x['pathway_length']:], axis=1)

    return p_schedule_df


def sim_schedule_read(input_file,
                      id_col='caseID',
                      start_date=None, end_date=None,
                      schedule_time_basis='H'):
    """
    read in the FULL schedule into a dataframe
    also return the start time and sim duration

    Inputs
    ----------
    input_file - csv containing the schedule
        - caseID	arrival_timestamp	entity_name
        - ward_name_1	ward_los_1 ... ... ward_name_N	ward_los_N
    id_col - identifier column for the schedule - spell or batch id (default caseID)
    start_date - string of simulation start time in YYYY-MM-DD format (if none uses first arrival time)
    end_date - string of simulation start time in YYYY-MM-DD format (if none uses last arrival time)
    schedule_time_basis - time basis of the wait times H - hours, M - minutes, S - seconds

    Outputs
    ----------
    schedule_df -  schedule of patients with data in format for the simulation
                    - id_col, 'entity_name',
                    - 'sim_arrival_time' - seconds simnce start of simulation where patient arrives
                    - 'pathway' - list where index is each ward for each stage of the pathway
                    - 'pathway_duration' - list where index is length of stay in seconds for each stage of the pathway
    sim_duration - simulation duration (based on start and end time)
    dt_Start - simulation start date (for adapting timestamp post processing)
    """

    time_col = 'arrival_timestamp'

    # read on the file from csv
    schedule_df = pd.read_csv(input_file)
    time_col_ls = [time_col]

    for col in time_col_ls:
        if col in schedule_df:
            schedule_df[col] = pd.to_datetime(schedule_df[col])

    # start the midnight before first arrival and end the midnight after last
    dt_Schedule_Start = schedule_df[time_col].min().floor('1d')
    dt_Schedule_End = schedule_df[time_col].max().ceil('1d')

    # if start date is defined use that else use schedule start
    if start_date is None:
        dt_Start = dt_Schedule_Start
    else:
        dt_Start = max(dt.datetime.strptime(start_date, '%Y-%m-%d'), dt_Schedule_Start)

    # if end date is defined use that else use schedule start
    if end_date is None:
        dt_End = dt_Schedule_End
    else:
        dt_End = dt.datetime.strptime(end_date, '%Y-%m-%d')

    # convert the arrival into time since start of sim in seconds
    sim_duration = int((dt_End - dt_Start).total_seconds())
    schedule_df['sim_arrival_time'] = schedule_df[time_col].apply(lambda x: (x - dt_Start).total_seconds()).astype(int)

    # convert basis of schedule waits to sec
    time_bais_mult_dct = {'H': 3600, 'M': 60}
    time_basis_mult = time_bais_mult_dct.get(schedule_time_basis, 1)

    # extract to lists from the schedule the pathways and length of stays
    # spell_name, entity type (e.g. EL/NEL), arrival in sim seconds
    #   ... pathway (array of wards), pathway_duration (array of length of stay on wards in seconds)

    col_ls = [x for x in schedule_df.columns if 'ward_name' in x]
    schedule_df['pathway'] = schedule_df[col_ls].apply(lambda x: x.values, axis=1)
    schedule_df['pathway'] = schedule_df['pathway'].apply(lambda x: [v for v in x if v is not np.nan])

    col_ls = [x for x in schedule_df.columns if 'ward_los' in x]
    schedule_df['pathway_duration'] = schedule_df[col_ls].apply(lambda x: x.values, axis=1)
    schedule_df['pathway_duration'] = schedule_df['pathway_duration'].apply(
        lambda x: [int(time_basis_mult * v) for v in x if not np.isnan(v)])

    # return only the columns that are relevant for the simulation
    col_ls = [id_col, 'entity_name', 'sim_arrival_time', 'pathway', 'pathway_duration']
    schedule_df = schedule_df[col_ls]

    return schedule_df, sim_duration, dt_Start


def sim_schedule_sampled(schedule_df, sample_arrival=True, sample_los=True, sample_pathway=True):
    """sample the input schedule to give an alternative version for monte-carlo runs

    Inputs
    ----------

    schedule_df - 'Fixed' schedule for simulation input
                        - id_col, 'entity_name', 'sim_arrival_time'
                        - 'pathway', 'pathway_duration' (both as lists where index is value for each stage of pathway)

    sample_arrival     - True : sim_arrival_time is based on sampling inter-arrival period from the 'fixed' schedule
                        - False : sim_arrival_time as the 'fixed' schedule

    sample_los          - True : pathway_duration sampled from same pathways in the 'fixed' schedule
                        - False : pathway_duration as the 'fixed' schedule

    sample_pathway      - True : pathway sampled based on frequency of pathways in the 'fixed' schedule
                        - False : pathway as the 'fixed' schedule

    Outputs
    ----------
    sampled_schedule_df - Adjusted schedule based on sampling options (same format as schedule_df)

    """

    # Take a copy of the schedule as basis for adjustments
    sampled_schedule_df = schedule_df.copy()

    # Regenerate the arrival time (in seconds) by sampling the interarrival rates
    # then cumulatively adding these to the first arrival
    if sample_arrival:
        first_arrival = sampled_schedule_df.loc[0, 'sim_arrival_time']

        interarrival_ls = (sampled_schedule_df['sim_arrival_time'] - sampled_schedule_df['sim_arrival_time'].shift(1))
        interarrival_ls = interarrival_ls[1:].values

        n_sample = len(interarrival_ls)
        sample_interarrival_ls = rd.sample(sorted(interarrival_ls), n_sample)
        sample_arrival_ls = list(np.cumsum(sample_interarrival_ls) + first_arrival)
        sample_arrival_ls = [first_arrival] + sample_arrival_ls

        sampled_schedule_df['sim_arrival_time'] = sample_arrival_ls

    # number of arrivals by pathway
    pathway_counts = sampled_schedule_df['pathway'].value_counts()

    # For each pathway in the schedule sample length
    # Go through dataframe and shuffle the pathway duration
    if sample_los:
        for path in list(pathway_counts.index):
            mask_path = sampled_schedule_df['pathway'].isin([path])
            n_sample = sum(mask_path)
            path_los_sample = sampled_schedule_df[mask_path]['pathway_duration'].sample(n_sample).values
            sampled_schedule_df.loc[mask_path, 'pathway_duration'] = path_los_sample.copy()

    # Shuffle the entity and pathway data columns in the dataframe
    # Each case_id and arrival time has a shuffled pathway and pathway duration
    if sample_pathway:
        path_col_ls = ['entity_name', 'pathway', 'pathway_duration']
        rem_col_ls = [x for x in sampled_schedule_df.columns if x not in path_col_ls]

        pathway_sample_df = sampled_schedule_df[path_col_ls]
        pathway_sample_df = pathway_sample_df.reindex(np.random.permutation(pathway_sample_df.index)).reset_index(
            drop=True)

        sampled_schedule_df = pd.concat([sampled_schedule_df[rem_col_ls], pathway_sample_df], axis=1)

    return sampled_schedule_df


def sim_schedule_process(schedule_df,
                         warm_start=False):
    """process dataframe schedule of patients into a dictionary for passing to simulation
       option to include a warm start of patients where those at sim_time = 0 are on the appropriate ward with remaining los

    Inputs
    ----------
    schedule_df - patient schedule as dataframe with pathways and durations as lists (intermediate for processing)
    warm_start  - True : accounts for patients that should be on the ward
                - False : takes in patients only after the specified arrival time

    Outputs
    ----------
    patient_schedule_dct - patient schedule as dictionary
            - spell_name, entity type (e.g. EL/NEL), arrival in sim seconds
            - pathway (array of wards), pathway_duration (array of length of stay on wards in seconds)

    """

    # if warm start adapt the schedule so patients on ward arrive when sim time is zero
    # ... to the ward they are on (previous wards clipped from pathway)
    # .... and duration adapted (current ward takes in stay before sim start)
    # otherwise start with patients that are yet to arrive
    if warm_start:
        schedule_df = sim_include_warm_patients(schedule_df)
    else:
        mask_post_start_arrival = (schedule_df['sim_arrival_time'] >= 0)
        schedule_df = schedule_df[mask_post_start_arrival]

    # then convert this to a dictionary to add as key to the other configuration data
    patient_schedule_dct = {}
    for patient_type in schedule_df['entity_name'].unique():
        mask_type = schedule_df['entity_name'].isin([patient_type])
        type_schedule_dct = schedule_df[mask_type].reset_index(drop=True).to_dict(orient='index')
        patient_schedule_dct[patient_type] = type_schedule_dct

    return patient_schedule_dct
