def parse_dictionary_strings_as_numbers(data_dct):
    """
    read in a dictionary and converts strings where possible to integer of float

    Inputs
    ----------
    data_dct (dictionary) to be proceeded

    Outputs
    ----------
    data_dct (dictionary) with values as float or integer where possible
    """

    # go through the dictionary try to convert to integer, then float else leave as type
    for key, value in data_dct.items():
        if (str(value).isdigit()):
            data_dct[key] = int(value)
        elif (str(value).replace('.','').isdigit()):
            data_dct[key] = float(value)
    return(data_dct)

def flatten_dictionary_sub_keys(data_dct, sub_key_req):
    """
    extracts a flattened dictionary with a nested sub-key

    Inputs
    ----------
    data_dct (dictionary) to be proceeded with a nested dictionary
    sub_key_req (str) value of the sub dictionary key to be extracted

    Outputs
    ----------
    flat_dct (dictionary) with initial dictionary ke and sub_key_req_value
    """

    flat_dct = {}

    # go through the dictionary to find if nested dictionary has the key, extract and copy the value
    for key, sub_dct in data_dct.items():
        value_req = sub_dct.get(sub_key_req, None)
        if value_req is not None:
            flat_dct[key] = value_req

    return(flat_dct)
