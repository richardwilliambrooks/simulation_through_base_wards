import simpy

class WardResourceSchedule(simpy.PriorityResource):
    """ A class to create a ward resource object

    This is a child of the parent class simpy.PriorityResource it creates a ward resource object, a containe with a
    set capacity of beds.  A Process can interact with the ward resource object by requesting a bed, taking a bed,
    or returning a bed.  If all beds are currently in use when the request is made the Process must
    queue until the request can be fulfilled.

    Attributes
    ----------
    env:  simpy environment
    capacity: int
        the number of beds available
    name: str
        the name of the ward resource
    avg_los: float
        the average length of stay on the ward
    result_container: DataFrame
        a DataFrame to collect results of the model run

    Methods
    -------
    admit_patient()
        requests a bed of behalf of an entity, holds the bed for a duration based on avg_los, then returns the bed
    """

    def __init__(self, name, data_dct, env, result_container):
        super().__init__(env, data_dct['capacity'])
        self.env = env
        self.name = name
        self.result_container = result_container

        # added parameterization of whether to hold resource before next ward in the path is available (default - yes)
        if 'behaviour' in data_dct.keys():
            hold_until_next_str = data_dct['behaviour'].get('hold_until_next', 'Y')
            self.hold_until_next = (hold_until_next_str == 'Y')
        else:
            self.hold_until_next = True

    def admit_patient(self, pat, units):
        """ requests a bed of behalf of an entity, holds the bed for a duration defined in the schedule
        """

        # increment current_stay_num
        pat.current_stay_num += 1

        # obtain the length of stay from the patient
        # this has an array of ward moves and length of stay in hours
        los = pat.pathway_duration[0]

        # calls result_set.append_results() method to record info on bed request
        self.result_container.append_results(pat.caseID, pat.entity_name, self.name, self._env.now, "request_bed")

        bed_request = self.request()
        pat.bed_requests.append(bed_request)

        # check if a bed from the previous stay is taken
        if len(pat.bed_requests) > 1:
            previous_request = pat.bed_requests[pat.current_stay_num - 2]
            previous_unit = units[pat.previous_unit_name]
        else:
            previous_unit = None

        # if the bed from the previous ward can be released until the next one is ready release it
        if previous_unit is not None:
            if not previous_unit.hold_until_next:
                previous_unit.release(previous_request)
                self.result_container.append_results(pat.caseID, pat.entity_name, pat.previous_unit_name, self._env.now,
                                                     "end_bed")

        # wait for a bed in the next ward to be come available
        yield bed_request

        # if the bed in the next ward is available and the bed in previous ward has not been released then release it
        if previous_unit is not None:
            if previous_unit.hold_until_next:
                previous_unit.release(previous_request)
                self.result_container.append_results(pat.caseID, pat.entity_name, pat.previous_unit_name, self._env.now,
                                                     "end_bed")

        # calls result_set.append_results() method to record info on when patient received bed
        self.result_container.append_results(pat.caseID, pat.entity_name, self.name, self._env.now, "start_bed")

        # freeze for duration of los
        yield self._env.timeout(los)

        # remove destination at the head of patient.pathway list as they have just completed this ward stay
        pat.pathway.pop(0)
        pat.pathway_duration.pop(0)

        # if there are no more destinations in list then release the bed now
        if len(pat.pathway) == 0:
            current_request = pat.bed_requests[pat.current_stay_num - 1]
            current_unit = units[self.name]
            current_unit.release(current_request)
            self.result_container.append_results(pat.caseID, pat.entity_name, self.name, self._env.now, "end_bed")
            self.result_container.append_results(pat.caseID, pat.entity_name, "EXIT", self._env.now, "discharge")
        else:
            # otherwise route patient back through admit_patient method for their next destination
            next_unit_name = pat.pathway[0]
            pat.previous_unit_name = self.name
            destination = units[next_unit_name]
            self.env.process(destination.admit_patient(pat, units))
