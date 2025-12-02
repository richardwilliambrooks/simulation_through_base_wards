
# Patients are allocated a pathway from a schedule with length of stay and pathway
class EntityGeneratorSchedule:
    """
     Parameters
     ----------
     env: simpy environment
      units: dict
           a dictionary of ward resource() objects keyed by name
      entity_counter: int
           a counter that is incremented as each new entity is generated
     entity_name: str
           name of the entity - for patients this is a cohort class
     entity_class: class
           the class of entity to be generated
     arrival_rate: float
           the average number of entity arrivals per simulation time unit
     pathways: list
           a nested list containing lists of destinations
     pathways_weights:
           a list of probabilities of each entity following each pathway
     entity_data: dict
           a dictionary of attributes of the entity to be generated
     pathway_data: dict
           a dictionary of pathways (ward lists) and weightings
     """

    def __init__(self, env, units, entity_class, entity_type, entity_counter, entity_data_dct, schedule_data_dct):

        self.env = env
        self.entity_counter = entity_counter
        self.entity_type = entity_type
        self.units = units
        self.entity_class = entity_class
        self.entity_attributes = entity_data_dct
        self.schedule = schedule_data_dct

    def generate_entities(self):
        """generates entities, allocates them a pathway and sends them to their first destination

        Goes the the schedule of entities (patients) to get the next patient and first ward
        Waits for the patient arrival to equal simulation time, requests to the first ward and update the sim time
        If there are still patients in the schedule move onto the next else stop the process
        """

        patients_to_admit = True

        while patients_to_admit:
            # the current time
            t_now = self.env.now

            # get the attributes of patient from schedule
            current_entity_attributes = self.schedule[self.entity_counter]

            # entity object is generated, of whatever Class and attributes are passed
            entity = self.entity_class(self.entity_counter, **current_entity_attributes)

            # the wait for the next arrival is the time of the next arrival minus now
            sampled_interarrival = current_entity_attributes['sim_arrival_time'] - t_now

            # for debugging
            # print(t_now, current_entity_attributes['sim_arrival_time'], self.entity_type , self.entity_counter, entity.pathway)

            # the name of the entity's next unit is taken from the head of the entity's pathway list
            next_unit_name = entity.pathway[0]

            # the entity's destination is a ward resource object selected from the dictionary of units by name
            destination = self.units[next_unit_name]

            # wait fot the patient to arrive
            yield self.env.timeout(sampled_interarrival)

            # entity's arrival_time attribute is set to current simulation time
            t_now = self.env.now
            entity.arrival_time = t_now

            # the entity is passed to the ward resource.admit_patient() method of their destination
            self.env.process(destination.admit_patient(entity, self.units))

            # increase the counter
            next_entity = self.entity_counter + 1

            # check if there are any more patients on the list otherwise end process
            if next_entity in self.schedule.keys():
                self.entity_counter = next_entity
            else:
                patients_to_admit = False