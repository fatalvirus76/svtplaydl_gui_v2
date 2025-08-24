# widgets/job_table_widget.py
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QTableWidget, QLineEdit, 
                             QAbstractItemView, QHeaderView)
from PyQt6.QtCore import Qt

class JobTableWidget(QWidget):
    """
    A custom widget that contains a search bar and a table view
    for displaying jobs (queue, history, watchlist).
    """
    def __init__(self, headers):
        super().__init__()
        self.headers = headers
        self.table_data = {} # Store underlying data objects by row index

        # --- Layout ---
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # --- Search/Filter Input ---
        self.filter_input = QLineEdit()
        self.filter_input.setPlaceholderText("Sök...")
        self.filter_input.textChanged.connect(self.filter_table)
        layout.addWidget(self.filter_input)

        # --- Table Widget ---
        self.table = QTableWidget()
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        layout.addWidget(self.table)
        
        self.setLayout(layout)

    def filter_table(self, text):
        """Hides rows that do not match the filter text."""
        for row in range(self.table.rowCount()):
            match = False
            for col in range(self.table.columnCount()):
                item = self.table.item(row, col)
                if item and text.lower() in item.text().lower():
                    match = True
                    break
            self.table.setRowHidden(row, not match)

    def get_selected_job_ids(self):
        """Returns the job_id of the selected rows."""
        selected_ids = []
        selected_rows = {index.row() for index in self.table.selectedIndexes()}
        for row in selected_rows:
            # Assumes the job object is stored with the first item in the row
            item = self.table.item(row, 0)
            if item:
                selected_ids.append(item.data(Qt.ItemDataRole.UserRole))
        return selected_ids

