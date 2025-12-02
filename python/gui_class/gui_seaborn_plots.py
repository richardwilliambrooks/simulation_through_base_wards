import matplotlib.pyplot as plt
import seaborn as sns
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas

class SeabornCanvas(FigureCanvas):
    """

    pyside matplotlib canvas embedding a seaborn plot
    drawn by plot function

    """

    def __init__(self, plot_func, parent=None):
        self.fig, self.ax = plt.subplots(figsize=(5, 4))
        super().__init__(self.fig)
        self.setParent(parent)
        self.plot_func = plot_func

    def update_plot(self, data, **kwargs):
        self.ax.clear()
        self.plot_func(self.ax, data, **kwargs)
        self.draw()

def plot_scatter(ax, data, x_col="bill_length_mm", y_col="bill_depth_mm"):

    """

    first pass seaborn scatter plot that is compatible with the FigureCanvas widget class

    """

    sns.scatterplot(data=data, x=x_col, y=y_col,
                    hue="species", ax=ax)
    ax.set_title(f"Penguin Scatterplot: {x_col} vs {y_col}")

def plot_line(ax, data, x_col="snapshot_timestamp", y_col="value", group_col = "variable",
              title  = 'line plot', tick_marks = None):

    """

    first pass seaborn line plot that is compatible with the FigureCanvas widget class

    """

    sns.lineplot(x=x_col, y=y_col, hue=group_col, data=data,ax=ax)

    ax.set_title(f"{title}: {x_col} vs {y_col}")

    if tick_marks is not None:
        time_points = data[x_col].nunique()
        ax.set_xticks(ax.get_xticks()[::int(time_points / tick_marks)])