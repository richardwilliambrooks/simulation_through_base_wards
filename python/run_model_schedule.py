# --------------------------------------------------------------------------
# Run Model from Schedule
#
# Runs the simulation model with multiple wards and pathways
# Length of stay sampled from a poisson distribution based on ward
# --------------------------------------------------------------------------

import pandas as pd
import datetime as dt
import os
import sys

pd.options.mode.copy_on_write = True

# --- Simulation Model Class ---
from sim_model_patient_schedule import SimModelSchedule

# --- Support Functions ---
from utils.utils_read_configuration import load_json_file, save_json_file
from utils.utils_read_shuffle_schedule import sim_schedule_read, sim_schedule_process, sim_schedule_sampled

# ---- Main Functions

def read_config_from_json_simulation_from_schedule(config_file = 'Run_Schedule_Params_AB_1',
                                                   print_debug = False):
    """
    run the simulation batch based on a dictionary with configurations
    reads and processes the schedule in csv format into a simulation schedule
    for runs after the first one applies defined (arrival time, ward length of stay and pathway) sampling to generate schedules
    write the results to a csv file in event log format

    Inputs
    ----------
    config_file - file defining simulation in json format
    print_debug - whether to print debug to console

    Outputs
    ----------
    file_read - whether the json file has been processed correctly
    sim_config_dct - dictionary of simulation parameters
        ... inputs in the format for run_simulation_from_schedule

    """

    wk_path = os.getcwd()
    static_path = os.path.join(wk_path, 'static')

    # read the configuration file from dictionary
    config_filename = os.path.join(static_path, config_file + '.json')

    sim_config_dct, file_read, load_error_str = load_json_file(config_filename)

    # read the configuration file
    if file_read:
        if print_debug:
            print("INFO : JSON Configuration loaded and validated : %s" % config_filename)
    else:
        if print_debug:
            print("ERROR : JSON Configuration loaded and validation failed : %s" % config_filename + ' : ' + load_error_str)
        return(False,None)

    # check if json has all the top level keys - this is an example validation, further maybe needed
    act_keys_ls = sim_config_dct.keys()
    exp_keys_ls = ['parameters', 'wards', 'entities', 'schedules']

    if set(exp_keys_ls) > set(act_keys_ls):
        if print_debug:
            print("ERROR : JSON Configuration does not have all the required keys : %s" % config_filename)
        exit()

    return (file_read, sim_config_dct)

def save_simulation_config_to_json(config_file = 'Run_Schedule_Params_AB_1',
                                 sim_config_dct = None,
                                 print_debug = False):

    """
    saves the configuration file to json file to be re-loaded later

    Inputs
    ----------
    config_file - file defining simulation in json format
    sim_config_dct - dictionary of simulation parameters
        ... inputs in the format for run_simulation_from_schedule
    print_debug - whether to print debug to console

    Outputs
    ----------
    file_write - whether the json file has been saved

    """

    wk_path = os.getcwd()
    static_path = os.path.join(wk_path, 'static')

    # read the configuration file from dictionary
    config_filename = os.path.join(static_path, config_file + '.json')

    if sim_config_dct is not None:
        file_write = save_json_file(config_filename, sim_config_dct)
    else:
        file_write = False

    if print_debug:
        if file_write:
            print("SAVED : JSON Configuration : %s" % config_filename)
        else:
            print("ERROR : Failed to Save JSON Configuration : %s" % config_filename)


    return (file_write)





def run_simulation_from_schedule(sim_config_dct, print_debug = False):
    """
    run the simulation batch based on a dictionary with configurations
    reads and processes the schedule in csv format into a simulation schedule
    for runs after the first one applies defined (arrival time, ward length of stay and pathway) sampling to generate schedules
    write the results to a csv file in event log format

    Inputs
    ----------
    sim_config_dct - dictionary of simulation parameters
        ... run parameters - number/dates/warm start
        ... entities - names with priorities of entering wards
        ... wards - resources with capacity
        ... schedule - csv file containing entity arrivals, types, ward paths and ward length of stays

    print_debug - whether to print debug to console

    Outputs
    ----------
    multi_run_results_df - simulated output of multiple runs in event log format
        ... case ID
        ... run number - TYPE_RUN#, where type based on configuration dictionary
        ... act_timestamp - time (datetime)
        ... activity - ward location
        ... act_type - status request made, bed start / end occupancy
        ... patient type
    """

    wk_path = os.getcwd()
    output_path = os.path.join(wk_path, 'secret/output')

    dt_run_start = dt.datetime.now()

    # read in the configuration parameters
    output_file = sim_config_dct['parameters'].get('output_file', 'run_patient_schedule')
    sim_runs = sim_config_dct['parameters'].get('sim_runs', 1)
    sim_los_basis = sim_config_dct['parameters'].get('sim_los_basis', 'H')
    sim_output_every_iteration_str = sim_config_dct['parameters'].get('output_every_iteration', 'N')
    sim_start_date = sim_config_dct['parameters'].get('start_date', None)
    sim_end_date = sim_config_dct['parameters'].get('end_date', None)
    sim_warm_start_str = sim_config_dct['parameters'].get('warm_start', 'N')
    sim_sample_pathway_str = sim_config_dct['parameters'].get('sample_pathway', 'N')
    sim_sample_los_str = sim_config_dct['parameters'].get('sample_los', 'N')
    sim_sample_arrival_str = sim_config_dct['parameters'].get('sample_arrival', 'N')
    schedule_input_path = sim_config_dct['parameters'].get('schedule_input_path', 'secret/input')

    # define the output file name
    output_filename = os.path.join(output_path, output_file + '.csv')

    # create empty dataframe to store results across runs
    multi_run_results_df = pd.DataFrame(columns=["pseudoCaseID", "entity_name", "activity", "timestamp", "act_type", "run_number"])

    # loop through the schedules
    for run_schedule, config_file in sim_config_dct['schedules'].items():

        # run the model
        for sim_run in range(sim_runs):

            run = run_schedule + '_' + str(int(sim_run))

            if print_debug:
                print('RUNNING : ', dt.datetime.now(), (dt.datetime.now() - dt_run_start).total_seconds(),
                      run, config_file)

            # read the schedule
            sim_input_file = os.path.join(schedule_input_path, config_file + '.csv')

            sim_schedule_df, sim_duration, sim_dt_start = sim_schedule_read(sim_input_file,
                                                                 start_date=sim_start_date, end_date=sim_end_date,
                                                                 schedule_time_basis = sim_los_basis)

            # define if warm start is needed and want to sample los (set no on first run)
            sim_warm_start = (sim_warm_start_str == 'Y')
            sim_sample_los = (sim_sample_los_str == 'Y')
            sim_sample_pathway = (sim_sample_pathway_str == 'Y')
            sim_sample_arrival = (sim_sample_arrival_str == 'Y')

            # For the first run take the input schedule, for subsequent runs apply the sampling
            if sim_run > 0:
                sim_schedule_df = sim_schedule_sampled(sim_schedule_df,
                                                       sample_arrival=sim_sample_arrival, sample_los=sim_sample_los,
                                                       sample_pathway=sim_sample_pathway)

            # convert schedule of patients to a dictionary
            sim_schedule_dct = sim_schedule_process(sim_schedule_df, warm_start = sim_warm_start)

            # combine schedule with the configuration dictionary
            run_config_dct = sim_config_dct.copy()
            run_config_dct['schedule'] = sim_schedule_dct
            run_config_dct['parameters']['sim_duration'] = sim_duration

            # run the model
            sim_model = SimModelSchedule(run, run_config_dct)
            sim_model.run()

            # collate the results from the dataframe
            run_results_df = sim_model.run_results.result_df.copy()
            run_results_df['config'] = config_file
            run_results_df['act_timestamp'] = run_results_df['timestamp'].apply(lambda x : dt.timedelta(seconds = x)) + sim_dt_start
            multi_run_results_df = pd.concat([multi_run_results_df, run_results_df])

            # periodic extract of results needed
            if sim_output_every_iteration_str == 'Y':
                multi_run_results_df.to_csv(output_filename)

    # final extract of results
    if sim_output_every_iteration_str != 'Y':
        multi_run_results_df.to_csv(output_filename)

    if print_debug:
        print('COMPLETED : ', dt.datetime.now(), (dt.datetime.now() - dt_run_start).total_seconds(), output_file)

    return(multi_run_results_df)


# run the model with a defined or specified config file
if __name__ == '__main__':

    if len(sys.argv)<2:
        sim_config_file = 'Run_Schedule_Params_A' # default if parameter is not set
    else:
        sim_config_file = sys.argv[1]


    valid_json, config_dct = read_config_from_json_simulation_from_schedule(sim_config_file)

    if(valid_json):
        run_simulation_from_schedule(config_dct)