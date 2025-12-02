import json
import os

# -----------------------------------------------------------------------------------------------------------------------------
def load_json_file(json_filename):
    # Loads a JSON file
    # Inputs    sFileJSON : data filepath
    # Returns   d_data : JSON file as dictionary
    #           bPass :True/False depending on any errors found
    #           lsErr : List of Errors and location ()
    """A function to read in JSON file

    Attributes
    ----------

    json_filename: str
        full file path to JSON file

    Methods
    -------
        reads in a json file to dictionary, returns error string if not found

    Returns
    -------
        returns dictionary (read from JSON file)
        true/false if data has been read
        error_string detailing the error (None if successful)

    """

    # check the file exists
    if os.path.exists(json_filename):
        try:
            with open(json_filename) as json_file:
                data_dct = json.load(json_file)
            return data_dct,True,None
        except:
            error_string = 'ERROR : Unable to Load JSON %s'
            return None, False, error_string

    else:
        error_string = 'ERROR : File Does Not Exist JSON %s'
        return None, False, error_string

# -----------------------------------------------------------------------------------------------------------------------------
def save_json_file(json_filename, data_dct):
    # Loads a JSON file
    # Inputs    sFileJSON : data filepath
    #           data_dct: data to be written to file
    #
    # Returns
    #           bPass :True/False depending on any errors found
    """A function to read in JSON file

    Attributes
    ----------

    json_filename: str
        full file path to JSON file

    Methods
    -------
        reads in a json file to dictionary, returns error string if not found

    Returns
    -------
        true/false if data has been saved

    """
    try:
        with open(json_filename, 'w') as json_file:
            json.dump(data_dct,json_file, indent = 4)
        return True
    except:
        error_string = 'ERROR : Unable to Load JSON %s'
        return False

# -----------------------------------------------------------------------------------------------------------------------------