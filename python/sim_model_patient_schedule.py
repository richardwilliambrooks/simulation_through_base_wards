import simpy

# --- Simulation Model Component Class ---
from sim_class.class_patient import Patient
from sim_class.class_entity_generator_schedule import EntityGeneratorSchedule
from sim_class.class_ward_resource_schedule import WardResourceSchedule
from sim_class.class_result_set import ResultSet

import warnings

warnings.simplefilter(action='ignore', category=FutureWarning)

class SimModelSchedule:
    """simulation model that takes in a schedule of patients with fixed arrival and length of stay
    takes in a dictionary of patient types with priority, ward with capacity
    and schedule patients with paths of ward and los on each ward"""

    # runs continuously for the duration of the simulation until runs out of patients

    def __init__(self, run_number, config_dct):
        self.run_number = run_number
        self.env = simpy.Environment()
        self.patient_counter = 0
        self.run_results = ResultSet(self.run_number)
        self.entity_type = Patient
        self.sim_duration = config_dct['parameters']['sim_duration']
        self.wards = config_dct['wards']
        self.entities = config_dct['entities']
        self.schedule = config_dct['schedule']

        # create ward resource objects
        self.units = {}
        for ward_name, ward_data_dct in self.wards.items():
            self.units[ward_name] = WardResourceSchedule(ward_name, ward_data_dct, self.env, self.run_results)

    def run(self):
        """create entities and feed in associated pathways of patient types
        """

        # go through dictionary of entities and create process for generating them
        for entity_name, entity_data_dct in self.entities.items():
            entity_schedule_dct = self.schedule[entity_name]

            self.env.process(
                EntityGeneratorSchedule(self.env, self.units, self.entity_type, entity_name, self.patient_counter,
                                 entity_data_dct, entity_schedule_dct).generate_entities())

        # start patient generator by calling entity_generator class method "generate_entites"
        self.env.run(until=self.sim_duration)
