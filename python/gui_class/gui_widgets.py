import PySide6.QtWidgets as qtw
import PySide6.QtCore as qt

class QbTableDictonaryEditor(qtw.QWidget):
    """
    configuration of a table to view and edit data in a dictionary

    """

    # create all the widgets in the GUI
    # -- data_dct (dict) dictionary containing the data {value:key}
    # -- table_label (str) label to be displayed above the table
    # -- window_width (int) window height in pixels : None is auto-size
    # -- window_height (int) window height in pixels : None is auto-size
    # -- print_debug (bool) option to display messages to the console for debugging


    def __init__(self, data_dct: dict,
                 table_label = "Edit values in the table below:",
                 window_height=None,
                 window_width=500,
                 print_debug = False):
        super().__init__()

        # store the dictionary within the class
        self.data_dct = data_dct
        self.print_debug = print_debug

        # Create label
        self.label = qtw.QLabel(table_label)

        # Create table
        self.table = qtw.QTableWidget(len(data_dct), 2)
        self.table.setHorizontalHeaderLabels(["Key", "Value"])

        # Fill table with dictionary values
        self.fill_table()

        # Connect change event
        self.table.itemChanged.connect(self.update_dict)


        # add buttons to layout
        layout = qtw.QVBoxLayout(self)
        layout.addWidget(self.label)
        layout.addWidget(self.table)

        # set width and height if defined
        if window_width is not None:
            self.setMinimumWidth(window_width)

        if window_height is not None:
            self.setMinimumHeight(window_height)

    # read data from the class dictionary to the table
    def fill_table(self):
        for row, (key, value) in enumerate(self.data_dct.items()):
            key_item = qtw.QTableWidgetItem(str(key))
            key_item.setFlags(key_item.flags())
            value_item = qtw.QTableWidgetItem(str(value))
            self.table.setItem(row, 0, key_item)
            self.table.setItem(row, 1, value_item)

    # Update the dictionary on a button press
    def update_dict(self, item):
        row = item.row()
        col = item.column()

        if col == 1: # Only values can change
            key = self.table.item(row, 0).text()
            new_value = item.text()
            self.data_dct[key] = new_value

            if self.print_debug:
                print(f"Updated: {key} -> {new_value}")

    # return the contents of the dictionary in the app
    def return_dct(self):
        return self.data_dct

    # update / refresh the table with the dictionary data
    def update_table(self, new_data_dct):
        self.data_dct = new_data_dct
        self.fill_table()


class QbComboSelectorDialog(qtw.QDialog):
    """Popup window with checkboxes for species selection."""
    selection_changed = qt.Signal(list)

    def __init__(self, species_list, selected, parent=None,
                 window_label="Select From the Table Below:",
                 window_height=None,
                 window_width=500,
                 print_debug=False):
        super().__init__(parent)

        # print debug option
        self.print_debug = print_debug

        # set title
        self.setWindowTitle(window_label)

        # set width and height if defined
        if window_width is not None:
            self.setMinimumWidth(window_width)

        if window_height is not None:
            self.setMinimumHeight(window_height)

        layout = qtw.QVBoxLayout(self)

        # Scrollable area (in case many categories)
        scroll = qtw.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_content = qtw.QWidget()
        scroll_layout = qtw.QVBoxLayout(scroll_content)

        self.checkboxes = []
        for sp in species_list:
            cb = qtw.QCheckBox(sp)
            cb.setChecked(sp in selected)
            scroll_layout.addWidget(cb)
            self.checkboxes.append(cb)

        scroll.setWidget(scroll_content)
        layout.addWidget(scroll)

        # OK / Cancel buttons
        buttons = qtw.QDialogButtonBox(qtw.QDialogButtonBox.Ok | qtw.QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        if self.print_debug:
            print(f"QbComboSelectorDialog : Opened")

    def get_selection(self):

        selected_values_ls = [cb.text() for cb in self.checkboxes if cb.isChecked()]

        """Return all selections."""
        if self.print_debug:
            print(f"QbComboSelectorDialog : Selection  {selected_values_ls}")

        return selected_values_ls