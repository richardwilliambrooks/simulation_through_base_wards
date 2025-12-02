

class Patient:
    """A class that represents a patient entity

    Attributes
    ----------

    arrival_time: float
        the moment in simulation time that the patient entity was generated.  Initially set to time zero.

    patient_counter: int
        a counter that is incremented as each new patient is generated

    pseudoCaseID: int
        a patient identifier which is the same as patient_counter

    pathway: list
        a list that can later be populated with a list of destinations the patient will go to

    kwargs: dict
        a dictionary of attributes that can be varied according to use case

    Methods
    -------

    __str__()
        returns the patient entities pseudoCaseID and arrival_time

    """
    def __init__(self, patient_counter, **kwargs):
        """
        Parameters
        ----------

        patient_counter: int
            a counter that is incremented as each new patient is generated

        kwargs: dict
            a dictionary of attributes that can be varied according to use case
         
        """
        self.arrival_time = 0
        self.patient_counter = patient_counter
        self.pseudoCaseID = self.patient_counter
        self.pathway = []
        self.previous_unit_name = ""
        self.current_stay_num = 0
        self.bed_requests = []
        for k, v in kwargs.items():
            setattr(self, k, v)

    def __str__(self):
        """returns the patient entities pseudoCaseID and arrival_time""" 
        return f"patient {self.pseudoCaseID} is a patient generated at time {self.arrival_time}"

