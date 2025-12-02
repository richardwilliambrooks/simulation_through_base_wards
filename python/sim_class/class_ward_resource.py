import simpy
import random

class WardResource(simpy.PriorityResource):
    """ A class to create a Ward_resource object

    This is a child of the parent class simpy.PriorityResource it creates a Ward_resource object, a containe with a 
    set capacity of beds.  A Process can interact with the Ward_resource object by requesting a bed, taking a bed, 
    or returning a bed.  If all beds are currently in use when the request is made the Process must 
    queue until the request can be fulfilled.  

    Attributes
    ----------

    env:  simpy environment

    capacity: int
        the number of beds available

    name: str
        the name of the Ward_resource
    
    avg_los: float
        the average length of stay on the ward

    result_container: DataFrame
        a DataFrame to collect results of the model run

    Methods
    -------

    admit_patient()
        requests a bed of behalf of an entity, holds the bed for a duration based on avg_los, then returns the bed

    """

    """
    def __init__(self, env, capacity, name, avg_los, result_container):
        super().__init__(env, capacity)
        self.env = env
        self.name = name
        self.avg_los = avg_los
        self.result_container = result_container
    """

    def __init__(self, name, data_dct, env, result_container):
        super().__init__(env, data_dct['capacity'])
        self.env = env
        self.name = name
        self.result_container = result_container

        if 'los' in data_dct.keys():
            self.avg_los = data_dct['los']


    def admit_patient(self, pat, units):
        """ requests a bed of behalf of an entity, holds the bed for a duration based on avg_los, then releases the bed

        Calls result_set.append_results() method to record information around the bed request, use of bed, 
        and release of bed.  Then checks entity.pathway and routes them back into admit_patient if they have any remaining
        destination in the list.

        Parameters
        ----------

        pat: object
            an entity that will interact with the bed
        
        units: dict
            a dictionary of Ward_resource() objects keyed by name

        """
        # samples a length of stay (los) from a distribution based around avg_los
        los = random.expovariate(1.0 / self.avg_los)
        # calls result_set.append_results() method to record info on bed request
        self.result_container.append_results(pat.pseudoCaseID, pat.entity_name, self.name, self._env.now, "request_bed")
        # the bed is requested here, and will be released at the end of with block
        with self.request() as req:
                 # freeze until request can be fulfilled
                 yield req
                 # calls result_set.append_results() method to record info on when patient received bed
                 self.result_container.append_results(pat.pseudoCaseID, pat.entity_name, self.name, self._env.now, "start_bed")
                 # freeze for duration of los  
                 yield self._env.timeout(los)
                 # calls result_set.append_results() method to record info on when patient released bed
                 self.result_container.append_results(pat.pseudoCaseID, pat.entity_name, self.name, self._env.now, "end_bed")
        # remove destination at the head of patient.pathway list as they have just complete this ward stay
        pat.pathway.pop(0)
        # if their are no more destinations in list then pass
        if len(pat.pathway) == 0:
            pass
        else:
            # ptherwise route patient back through admit_patient method for their next destination
            next_unit_name = pat.pathway[0]
            destination = units[next_unit_name]
            self.env.process(destination.admit_patient(pat, units))
             
