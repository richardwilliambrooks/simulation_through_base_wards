# --------------------------------------------------------------------------
# GUI Model from Schedule
#
# Provides a PySide app to load and edit configuration parameters and run the simulation
# --------------------------------------------------------------------------

import sys
import pandas as pd

import PySide6.QtWidgets as qtw
import utils.utils_base_data_processing as ut
import PySide6.QtCore as qt
import PySide6.QtGui as qtg


from run_model_schedule import (read_config_from_json_simulation_from_schedule, run_simulation_from_schedule,
                                save_simulation_config_to_json)
from sim_calculate_occupancy import (calculate_sim_occupancy,occupancy_across_runs,read_occupancy_from_csv)

from gui_class.gui_widgets import (QbTableDictonaryEditor,QbComboSelectorDialog)
from gui_class.gui_seaborn_plots import (SeabornCanvas, plot_line)

class MainWindow(qtw.QWidget):
    """
    configuration of the main app window

    """

    # create all the widgets in the GUI
    # -- sim_initial_config_file (str) string to the simulation configuration parameters file initially read in
    # -- print_debug (bool) option to display messages to the console for debugging

    # -- window_width (int) window height in pixels : None is auto-size
    # -- window_height (int) window height in pixels : None is auto-size
    # -- gui_control_dct
    # --- --- print_debug (bool) option to display messages to the console for debugging
    # --- --- sim_read_occupancy_from_csv  (bool) option to read calculated occupancy on reading the json configuration file
    # --- --- save_json_config_after_calculation  (bool) save / overwrite the json configuration file after running

    def __init__(self, parent=None,
                 sim_initial_config_file = 'Run_Schedule_Params_A',
                 window_height = None,
                 window_width = None,
                 app_icon = 'icon/app_icon.png',
                 gui_control_dct = {}):
        super().__init__(parent)

        # read in the simulation configuration parameters
        self.sim_configuration_json = sim_initial_config_file

        # debug flag
        self.print_debug = gui_control_dct.get('print_debug',False)

        # option to read in occupancy dataframe from config if exists
        self.sim_read_occupancy_from_csv = gui_control_dct.get('sim_read_occupancy_from_csv',True)

        # option to read in occupancy dataframe from config if exists
        self.save_json_config_after_calculation = gui_control_dct.get('save_json_config_after_calculation',True)

        # read in the simulation configuration dictionary
        self.sim_configuration_dct_valid, self.sim_configuration_dct = \
            read_config_from_json_simulation_from_schedule(self.sim_configuration_json,
                                                           print_debug=self.print_debug)

        # set the outputs to None
        self.sim_event_log_output_df = None
        self.spell_state_transition_df = None
        self.state_occupancy_df = None

        # set the window title
        self.setWindowTitle('DES Through Base Wards v0_1')

        # Tabs
        self.tabs = qtw.QTabWidget()
        self.tab_setup = qtw.QWidget()
        layout_setup_tab = qtw.QVBoxLayout(self.tab_setup)

        self.tab_plot = qtw.QWidget()
        layout_plot_tab = qtw.QVBoxLayout(self.tab_plot)

        self.tabs.addTab(self.tab_setup, "Model Set Up")
        self.tabs.addTab(self.tab_plot , "Model Outputs")

        # Text box to enter the simulation configuration file
        label_run_config_file = qtw.QLabel("Simulation run configuration file")
        edit_run_config_file = qtw.QLineEdit(self.sim_configuration_json, parent=self)

        # Button to read inputs
        btn_read_inputs = qtw.QPushButton("Read Inputs", parent=self)
        btn_read_inputs.clicked.connect(self.btn_read_inputs_clicked)
        btn_read_inputs.setFixedSize(100, 60)

        # Button to run simulation
        btn_run_simulation = qtw.QPushButton("Run Simulation", parent=self)
        btn_run_simulation.clicked.connect(self.btn_run_simulation_clicked)
        btn_run_simulation.setFixedSize(100, 60)

        # Button to update plot
        btn_update_plots = qtw.QPushButton("Update Plots", parent=self)
        btn_update_plots.clicked.connect(self.btn_update_plots_clicked)
        btn_update_plots.setFixedSize(100, 60)

        # changing the configuration file txt
        edit_run_config_file.textChanged.connect(self.edit_run_config_file_text_changed)

        # table for run parameters
        parameters_dct = self.sim_configuration_dct.get('parameters',{'param':'error'})
        self.tab_edit_sim_parameters = QbTableDictonaryEditor(parameters_dct,
                                                              table_label= 'Simulation main parameters :',
                                                              window_height = 180,
                                                              print_debug=self.print_debug)


        # table for ward capacity
        ward_dct = self.sim_configuration_dct.get('wards',{'ward_name': {'capacity':0}})
        ward_capacity_dct = ut.flatten_dictionary_sub_keys(ward_dct,'capacity')
        self.tab_edit_ward_capacity = QbTableDictonaryEditor(ward_capacity_dct,
                                                             table_label='Ward capacities :',
                                                             window_height=180,
                                                             print_debug=self.print_debug)

        # Label for the Status
        self.label_app_status = qtw.QLabel("Application loaded")

        # add the widgets to the window layout
        main_layout = qtw.QVBoxLayout()
        main_layout.addWidget(self.tabs)
        self.setLayout(main_layout)

        main_layout .addWidget(self.label_app_status)

        # set-up tab layout
        layout_setup_tab.addWidget(label_run_config_file)
        layout_setup_tab.addWidget(edit_run_config_file)

        layout_setup_tab.addWidget(btn_read_inputs)
        layout_setup_tab.addWidget(btn_run_simulation)

        layout_setup_tab.addWidget(self.tab_edit_sim_parameters)
        layout_setup_tab.addWidget(self.tab_edit_ward_capacity)

        # plot layout initial parameters (these can later be filtered)
        self.plot_activity = 'location_move'
        self.plot_activity_options_ls = ['location_move']
        self.plot_act_type_ls = ['ward_tbc']
        self.plot_act_type_options_ls = self.plot_act_type_ls
        self.plot_disc_freq = '1h'

        # button to update plots
        layout_plot_tab.addWidget(btn_update_plots)

        # line plot filtering
        controls_layout = qtw.QHBoxLayout()
        self.dropdown_plot_activity_select = qtw.QComboBox()
        self.dropdown_plot_activity_select.addItems(self.plot_activity_options_ls)
        self.dropdown_plot_activity_select.setCurrentText(self.plot_activity)
        controls_layout.addWidget(qtw.QLabel('Activity :'))
        controls_layout.addWidget(self.dropdown_plot_activity_select)

        # combo box for selecting activity types
        self.btn_plot_activity_type_select = qtw.QPushButton()
        self.btn_plot_activity_type_select.clicked.connect(self.open_activity_type_select_dialog)
        controls_layout.addWidget(qtw.QLabel('Activity Types :'))
        controls_layout.addWidget(self.btn_plot_activity_type_select)
        self.btn_update_activity_type_select_text()

        layout_plot_tab.addLayout(controls_layout)

        # line plot results
        self.canvas_line_plot_occupancy_plot = SeabornCanvas(plot_line)
        layout_plot_tab.addWidget(self.canvas_line_plot_occupancy_plot)

        # set width and height if defined
        if window_width is not None:
            self.setMinimumWidth(window_width)

        if window_height is not None:
            self.setMinimumHeight(window_height)

        # add application icon
        if app_icon is not None:
            icon = qtg.QIcon(app_icon)
            self.setWindowIcon(icon)

    # update the simulation parameters in the table from the simulation configuration dictionary
    def update_sim_configuration_dct_from_tables(self):
        parameters_dct = self.tab_edit_sim_parameters.return_dct()
        self.sim_configuration_dct['parameters'] = ut.parse_dictionary_strings_as_numbers(parameters_dct)

    # update the ward capacity in the table from the simulation configuration dictionary
    # note that the ward key has a sub-dictionary with configuration parameters for each ward
    # the capacity is extracted from the nested sub-dictionary
    def update_ward_dct_from_tables(self):
        ward_capacity_dct = self.tab_edit_ward_capacity.return_dct()
        ward_capacity_dct = ut.parse_dictionary_strings_as_numbers(ward_capacity_dct)

        for key, value in ward_capacity_dct.items():
            self.sim_configuration_dct['wards'][key]['capacity'] = value

    # action to read in the simulation configuration on a button click
    # this reads in the configuration file specified in the configuration file select box and writes them to table
    def btn_read_inputs_clicked(self):

        if self.print_debug:
            print("Read Inputs Clicked")

        previous_sim_configuration_json_dct = self.sim_configuration_json

        # read in the configuration file
        self.sim_configuration_dct_valid, self.sim_configuration_dct = \
            read_config_from_json_simulation_from_schedule(self.sim_configuration_json,
                                                           print_debug=self.print_debug)

        # if the file is valid update the simulation parameter and ward capacity tables
        if self.sim_configuration_dct_valid:
            parameters_dct = self.sim_configuration_dct.get('parameters', {'param': 'error'})
            self.tab_edit_sim_parameters.update_table(parameters_dct)

            ward_dct = self.sim_configuration_dct.get('wards', {'ward_name': {'capacity': 0}})
            ward_capacity_dct = ut.flatten_dictionary_sub_keys(ward_dct, 'capacity')
            self.tab_edit_ward_capacity.update_table(ward_capacity_dct)

            # option to read the occupancy last generated if exists
            if self.sim_read_occupancy_from_csv:
                output_csv = parameters_dct.get('output_file',None)
                self.state_occupancy_df = read_occupancy_from_csv(output_csv + '_occ',
                                                                  print_debug=self.print_debug)
                self.update_activity_select_options_on_load()

            app_status = str.format('Completed Reading Simulation Parameters')
        else:
            self.sim_configuration_json = previous_sim_configuration_json_dct
            app_status = str.format('Failed Reading Simulation Parameters')

        self.label_app_status.setText(app_status)


    # action to run the simulation configuration on a button click
    # this reads in the configuration file specified in the configuration file select box and writes them to table
    def btn_run_simulation_clicked(self):

        if self.print_debug:
            print("Run Simulation Clicked")

        self.update_sim_configuration_dct_from_tables()
        self.update_ward_dct_from_tables()

        app_status = str.format('Starting Running the Simulation')
        self.label_app_status.setText(app_status)

        if self.sim_configuration_dct_valid:
            self.sim_event_log_output_df = run_simulation_from_schedule(self.sim_configuration_dct,
                                                                        print_debug=self.print_debug)
            app_status = str.format('Completed Running the Simulation')
        else:
            app_status = str.format('Failed Running the Simulation')

        self.label_app_status.setText(app_status)

        if self.sim_configuration_dct_valid:

            occupancy_output_file = self.sim_configuration_dct['parameters'].get('output_file','sim_output')

            self.spell_state_transition_df, self.state_occupancy_df = calculate_sim_occupancy(self.sim_event_log_output_df,
                                                                                              disc_freq='1h',
                                                                                              print_debug=self.print_debug,
                                                                                              save_output_to_csv= True,
                                                                                              outputfile=occupancy_output_file)
            # update activity select options when new data is loaded
            self.update_activity_select_options_on_load()

            # save the run configuration to json (so can be edited)
            if self.save_json_config_after_calculation:
                save_simulation_config_to_json(self.sim_configuration_json, self.sim_configuration_dct,
                                               self.print_debug)

            app_status = str.format('Completed Running the Simulation and Occupancy')
            self.label_app_status.setText(app_status)

    # action to update occupancy plots
    # calculates occupancy in a given activity (location_move/bed_request) and wards within this
    # draws a line plot
    def btn_update_plots_clicked(self):

        if self.sim_configuration_dct_valid:

            # get the output file for saving
            occupancy_output_file = self.sim_configuration_dct['parameters'].get('output_file', 'sim_output')

            # get the activity to be plotted
            self.plot_activity = self.dropdown_plot_activity_select.currentText()

            # get the occupancy across runs by activity and activity type
            plot_df = occupancy_across_runs(self.state_occupancy_df,
                                            self.plot_activity,
                                            act_type_ls=self.plot_act_type_ls,
                                            disc_freq=self.plot_disc_freq,
                                            print_debug=self.print_debug,
                                            save_output_to_csv=True,
                                            outputfile=occupancy_output_file)

            # update the status message
            app_status = str.format('Updated Occupancy Plot Data')
            self.label_app_status.setText(app_status)

            # plot the data as seaborn line plot on the canvas
            plot_df = pd.melt(plot_df.reset_index(), id_vars='snapshot_timestamp')

            self.canvas_line_plot_occupancy_plot.update_plot(plot_df, x_col="snapshot_timestamp",
                                                      y_col="value",
                                                      group_col = "variable")
            app_status = str.format('Updated Occupancy Plots')
            self.label_app_status.setText(app_status)


    # update activity button options
    def btn_update_activity_type_select_text(self):
        if self.plot_act_type_ls is not None:
            plot_act_type_list_text = ", ".join(self.plot_act_type_ls)

            # clip the text display length
            max_text_len = 20
            if(len(plot_act_type_list_text) > max_text_len):
                plot_act_type_list_text = plot_act_type_list_text[:max_text_len] + '...'

            self.btn_plot_activity_type_select.setText(plot_act_type_list_text)
        else:
            self.btn_plot_activity_type_select.setText("(none)")

    # update the activity types from the dialog box
    def open_activity_type_select_dialog(self):

        # update the activity plot options
        if self.state_occupancy_df is not None:
            self.plot_act_type_options_ls = self.state_occupancy_df[self.plot_activity].unique()
            self.plot_act_type_ls = [x for x in self.plot_act_type_ls if x in self.plot_act_type_options_ls]

        dlg = QbComboSelectorDialog(self.plot_act_type_options_ls,self.plot_act_type_ls, self, print_debug=True)
        if dlg.exec() == qtw.QDialog.Accepted:
            self.plot_act_type_ls = dlg.get_selection()
            self.btn_update_activity_type_select_text()

    # update activity_select options when data is loaded
    def update_activity_select_options_on_load(self):

        self.plot_activity_options_ls = [x for x in self.state_occupancy_df.columns if
                                         x not in ['run_number', 'snapshot_timestamp', 'count']]
        self.plot_activity = 'location_move'

        self.dropdown_plot_activity_select.clear()
        self.dropdown_plot_activity_select.addItems(self.plot_activity_options_ls)
        self.dropdown_plot_activity_select.setCurrentText(self.plot_activity)

        self.plot_act_type_options_ls =  self.state_occupancy_df[self.plot_activity].unique()
        self.plot_act_type_ls = [x for x in self.plot_act_type_options_ls if x not in ['none', 'EXIT', 'z.Waiting']]
        self.btn_update_activity_type_select_text()

    # read the simulation configuration parameter file name (when it is changed)
    def edit_run_config_file_text_changed(self, text):

        if self.print_debug:
            print("Json file changed %s",text)

        self.sim_configuration_json = text

# Create the application instance with a defined or specified config file
if __name__ == '__main__':

    # determine input arguments
    if len(sys.argv) < 2:
        sim_config_file = 'Run_Schedule_Params_A'  # default if parameter is not set
    else:
        sim_config_file = sys.argv[1]

    # gui run parameters
    default_gui_control_dct = {
        'read_occupancy_from_csv': True,
        'save_json_config_after_calculation': False,
        'print_debug': True
    }

    # create the gui application
    app = qtw.QApplication()

    # create the application window
    window = MainWindow(sim_initial_config_file = sim_config_file,
                        window_width = 800,
                        gui_control_dct = default_gui_control_dct)

    # show the application window
    window.show()

    # Start the event loop.
    app.exec()