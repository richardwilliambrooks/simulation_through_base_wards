import pandas as pd

# result set class
                 
class ResultSet:
   """ Class that creates a dataframe to collect results 

   Attributes
   ----------

   run_number: int
      the run number of the current simulation model instance
   
   result_df: DataFrame
      an empty DataFrame containing column headers 
   
   Methods
   -------

   append_results()
      writes data to result_df
     
   """
   def __init__(self, run_number):
      self.run_number = run_number
      self.result_df = pd.DataFrame(columns = ["pseudoCaseID", "patient_type","act_type", "timestamp", "activity", "run_number"])
   def append_results(self, pseudoCaseID, patient_type, act_type, timestamp, activity):
      """ writes data to result_df

      Parameters
      ----------

      pseudoCaseID: int
         the pseudoCaseID attribute of an entity

      patient_type: str
         the patient_type attribute of an entity

      activity: str
         the name attribute of a Ward_resource object

      timestamp: float
         the current simulation time 

      act_type: str
         a string specifying what the entity is doing, e.g. "requesting bed"

      run_number: int
         the run number of the current simulation model instance
      
      """
      self.result_df.loc[len(self.result_df)]=[pseudoCaseID, patient_type, activity, timestamp, act_type, self.run_number]