# AE4423-Project
Authors: Ties Timmerman 5636965, Tristan Roussou 4721640 and Delano van den Bosch 6127444 


%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
                                        Setup assignment 1a:
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

Data:
    1. `1a_DemandGroup4.xlsx` contains the input data required for the network and fleet development model.

Required packages:
    - gurobipy
    - pandas
    - numpy
    - matplotlib
    - cartopy

To install Cartopy, run:
    `conda install -c conda-forge cartopy`

Alternatively:
    `pip install cartopy`

Documents:
    - `hub_rotation_model.py` : defines and solves the network and fleet development optimisation model, including aircraft rotations and fleet composition.

Running the model:
    - Make sure `DemandGroup4.xlsx` is in the expected data location.
    - Run `hub_rotation_model.py`.

The script reads DemandGroup4.xlsx, generates feasible aircraft rotations,
optimises weekly profit and prints the network, fleet and KPIs.
Uncomment plot_routes() to generate the aircraft network maps.


%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
                                        Setup assignment 1b:
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

-->> Put the correct data-file in the 'data' folder in the format `Group_*.xlsx` and run `model_1b.py` and `column_generation_1b.py`. <<--

Data:
    1. `Group_*.xlsx` has data on:
        - Flights
        - Itineraries

Required packages:
    - gurobipy
    - pandas
    - matplotlib

Documents:
    - `initialization_1b.py`      : defines sets and parameters, as well as other constants
    - `kpis_1b.py`                : defines the KPIs which are to be calculated
    - `model_1b.py`               : defines, applies and validates the leg-based mathematical model in keypath formulation
    - `column_generation_1b.py`   : defines and applies the CG method based on the RMP
    - `validation_1b.py`          : defines validation measures and scenario building

Set run_sensitivity = True in model_1b.py to run the sensitivity scenarios.
Keep the plots/ folder available for the Column Generation output figure.