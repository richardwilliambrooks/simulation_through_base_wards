import random

class EntityGenerator:
    """ The basic class to create an entity generator

     Attributes
     ----------

     env: simpy environment

     entity_counter: int
          a counter that is incremented as each new entity is generated
     
     arrival_rate: float
          the average number of entity arrivals per simulation time unit
     
     units: dict
          a dictionary of Ward_resource() objects keyed by name

     pathways: list
          a nested list containing lists of destinations

     pathways_weights:
          a list of probabilities of each entity following each pathway

     entity_class: Class
          the class of entity to be generated
     
     entity_attributes: dict
          a dictionary of attributes of the entity to be generated

     Methods
     -------

     generate_entities()
          generates entities, allocates them a pathway and sends them to their first destination

     """

    def __init__(self, env, units, entity_class, entity_counter, entity_name, entity_data_dct, pathway_data_dct):
        """
         Parameters
         ----------

         env: simpy environment

          units: dict
               a dictionary of Ward_resource() objects keyed by name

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
        self.env = env
        self.entity_counter = entity_counter
        self.units = units
        self.entity_class = entity_class
        self.entity_attributes = entity_data_dct
        self.entity_attributes['entity_name'] = entity_name

        self.pathways = []
        self.pathway_weights = []

        for path_name, path_attributes in pathway_data_dct.items():
            self.pathways.append(path_attributes['pathway'])
            self.pathway_weights.append(path_attributes['weight'])

    def generate_entities(self):
        """generates entities, allocates them a pathway and sends them to their first destination"""
        # runs continuously for the duration of the simulation.
        while True:
            # the entity_counter is incremented by 1,
            self.entity_counter += 1
            # entity object is generated, of whatever Class and attributes are passed
            entity = self.entity_class(self.entity_counter, **self.entity_attributes)
            # entity's arrival_time attribute is set to current simulation time
            entity.arrival_time = self.env.now
            # pathway is selected from list according to the relative probability given by pathway_weights
            pathway = random.choices(self.pathways, self.pathway_weights)[0]
            # the entity's pathway attribute is updated to the selected pathway
            entity.pathway = pathway.copy()
            # the name of the entity's next unit is taken from the head of the entity's pathway list
            next_unit_name = entity.pathway[0]
            # the entity's destination is a Ward_resource object selected from the dictionary of units by name
            destination = self.units[next_unit_name]
            # the entity is passed to the Ward_resource.admit_patient() method of their destination
            self.env.process(destination.admit_patient(entity, self.units))
            # an interarrival time is sampled from a Poisson distribution based around the arrival_rate
            sampled_interarrival = random.expovariate(1.0 / self.entity_attributes['arrival_rate'])
            # the function freezes for the duration of this interarrival time
            yield self.env.timeout(sampled_interarrival)
