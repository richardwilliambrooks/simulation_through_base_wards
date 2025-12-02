# Discrete Event Simulation Through Base Wards (WIP Doccumenation)

Project Reference : **TBA**

Last Updated : **22-AUG-24**

Author: 
* Richard W Brooks : **riccardobrooks@gmail.com**

Key Stakeholders : 

## Overview
This repo contains a set of scripts that provide a framework of classes and a set of example scripts which can be used to create basic Simpy simulations.

This is an exploratory expansion of **AAF-012 Discrete Event Simulation Framework v1.3**



### Setting Up the R (or Python) Environment

The model requires the running of *R / Quarto / SQL*, which requires installation of:
- SQL connection to the TED NUH database
- [R Studio and R](https://posit.co/download/rstudio-desktop/)
- [Quarto](https://quarto.org/docs/computations/r.html)
- [Anaconda](https://docs.anaconda.com/anaconda/install/windows/) containing Python
- Python IDE (suggest either PyCharm or VSCode)

#### Setting Up the R Environment

The *R* script was developed in **version 4.3.3**.  Although the code **should** run in the latest version of R, the code should ideally be ran on this version.

To create the R environment:

- Download and install **version 4.3.3** release of R from [CRAN](https://cran.r-project.org/bin/windows/base/old/).
- Install the following packages:
    - odbc (for running SQL within R)
    - tidyverse (for data processing and graphing)
 
Note packages can be installed with R by running:

```{r chunk-label, include = FALSE}
install.packages(c("odbc", "tidyverse"))
````

### Setting Up the Python Environment

The python script was developed in v3.12.5. It requires the addition series of libraries, including the AA&F Event Log. This can be installed by:

1. Open Anaconda Powershell
2. Create a virtual environment  

```
conda create --name discrete_event_simulation_v3_12 python=3.12.5    
````

3. Activate the created **discrete_event_simulation_v3_12** environment by typing

```
conda activate wave_cardiology 
```

4. Navigate to the deploy folder.
5. Install the packages by typing

```
pip install -r requirements_python_3_12.txt      
```           

6. Downgrade the setup-tools by typing 'pip install setuptools==70.0.0'
  - This is to overcome an issue with an [upgrade incompatibility in setup tools](https://github.com/pypa/setuptools/issues/4483)  


7. Download [event log](https://infogitlab.hissdom/nuh/information-insight/activity-access/event-log-data-pipeline/-/tags/v1.2) tagged at version 1.2.1, as a tar.gz file.

8. Navigate to the location of the download. Install the package `pip` into your conda environment by typing 

```
pip install .
```



## Contents

The repo contains a set of scripts defining classes, and also a set of example scripts that use these classes in different ways.

### Overview

This simulates based on a **schedule** defined set of arrivals, patient types, ward paths and ward length of stay.

It allows running of a batch of variants of the input schedule.
    * The first run in a batch is based on the input schedule.
    * The subsequent runs in a batch have options to sample either the pathway, ward length of stay and arrival time to give variants to the schedule. This allows 'monte-carlo' runs to investigate uncertainty bounds within the simulations.

The set of runs are defined in the **configuration file**

* Parameters
    * "sim_runs": Number of runs (int)
    * "sim_los_basis" : basis of ward los values **H**ours **M**inutes or **S**econds
    * output_file": Name of outputs (csv file)
    * output_every_iteration : "Y/N" : Whether csv outputs are written in each run
    * "warm_start": "Y/N" : Whether simulation starts from a **warm start**
    * "start_date": yyyy-mm-dd, if this is set to None the date of patient with the earliest arrival_timestamp is used.
    * "end_date": yyyy-mm-dd, if this is set to None the date of patient with the last arrival_timestamp is used.
    * "sample_pathway" : "Y/N" : option to sample (shuffle) the pathways 
    * "sample_los" : "Y/N" : option to sample (shuffle) the ward length of stay on pathways 
    * "sample_arrival" : "Y/N" : option to sample the arrival time by sampling past inter-arrival times
* Entities
    * {**Patient Type** : Priority (int)}
* Wards
    * {**Ward Name** : Capacity (int),
       **Behaviour** : {"hold_until_next :"Y/N"} : option to modify behavior - holding bed on previous ward until one on the next is free }
* Schedule
    * {**Schedule Name** : csv file name}

The **schedule** is defined by a csv file with the following columns:
- **caseID** : identifier (typically a spell or episode ID)
- **arrival_timestamp** : time patient arrives to be admitted to first ward. *Timestamp yyyy-mm-dd hh:mm*
- **entity_name** : the **entity type** of the patient (in the example this is EL / NEL)
- **ward_name_1** : the first ward in the path
- **ward_los_1** : the time the patient spends on the first ward *float, time units defined in the config file*
- ... ...
- **ward_name_N** : the *Nth* ward in the path. *If this blank the patient has a shorter path*
- **ward_los_N** : the time the patient spends on the *Nth* ward

Where
- **ward_name_N** and **entity_name** in the schedule have to be in the config file
- **warm_start** 
    - set to 'Y' patients are in the ward based on arrival time and length of stay (assuming no capacity constraints). *The patients arrive in the processes at simulation time zero*
    - set to 'N' wards start empty and only patients with arrival_timestamp after start_date are admitted.

### Example Inmput Files

The example comes with example files:
-  two **configuration files** :  **Run_Schedule_Params_AB_1** and **Run_Schedule_Params_AB_2**. These just have different flabvours of arguments. These can be specified by passing the file name as an argument.
- two **schedule files**  : **Run_sample_schedule_A** and **Run_sample_schedule_B**. These have a repeating series of patients:
    -   3 to Jurgen Ward then Discharged
    -   1 to Jurgen, Marcos then Rich Ward
    -   1 to Jurgen then Marcos Ward
    -   1 to Jurgen then Rich Ward

These have 360 arrivals with an average arrival about every 6 hours.
The first schedule has average lengths of stay of 4, 80 then 48 hours for each stage.
The second schedule has  average lengths of stay of 9, 24 then 60 hours for each stage.
These are just for some variety and sense checking of the simulation.

### Output Format

The outputs from the simulation are in an event log format:
- The output is an event log format:
- **run_number** : simulation number
- **config** : reference to configuration file *(examples 4 and 5)*
- **pseudoCaseID** : patient identifier
- **timestamp** : simulation time (in seconds)
- **act_timestamp** : *yyyy-mm-dd hh:mm* actual time - start time plus simulation time *(examples 4 and 5)*
- **activity** : ward name
- **act_type** : 
    - request_bed : when a patient arrives (and requests a bed) 
    - start_bed : when they are admitted to the bed
    - end_bed : when they are discharged from the bed



