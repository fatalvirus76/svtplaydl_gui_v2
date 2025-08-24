# main_window.py
import sys
import os
from PyQt6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QTabWidget,
                             QMessageBox, QSystemTrayIcon, QMenu,
                             QLabel, QLineEdit, QPushButton,
                             QFileDialog, QTableWidgetItem, QApplication,
                             QCheckBox, QComboBox, QFormLayout, QSpinBox)
from PyQt6.QtCore import Qt, QTimer, QUrl, QProcess, pyqtSignal, QSettings

from PyQt6.QtGui import QIcon, QAction, QActionGroup

from data_models import DownloadJob, JobStatus
from dependency_checker import check_dependencies
from process_manager import ProcessManager
from widgets.job_table_widget import JobTableWidget
from widgets.debug_window import DebugWindow

class MainWindow(QMainWindow):
    log_message = pyqtSignal(str)

    def __init__(self, styles_path="styles"):
        super().__init__()
        
        # --- Settings Initialization ---
        self.settings = QSettings()
        
        self.setWindowTitle("SVT-DL GUI")
        self.setAcceptDrops(True)
        self.styles_path = styles_path

        self.debug_window = DebugWindow(self)
        self.setup_menu_bar()
        self.check_system_dependencies()

        self.download_queue = {}
        self.download_history = {}

        self.process_manager = ProcessManager()
        self.setup_ui()
        self.setup_connections()
        
        # Load all settings after the UI is created
        self.load_settings()

        self.clipboard = QApplication.clipboard()
        self.last_clipboard_text = ""
        self.clipboard_timer = QTimer(self)
        self.clipboard_timer.setInterval(2000)
        self.clipboard_timer.timeout.connect(self.monitor_clipboard)
        self.clipboard_timer.start()

        self.tray_icon = QSystemTrayIcon(self)
        if QIcon.hasThemeIcon("applications-internet"):
            self.tray_icon.setIcon(QIcon.fromTheme("applications-internet"))
        self.tray_icon.setToolTip("SVT-DL GUI")
        self.tray_icon.show()

    def setup_menu_bar(self):
        menu_bar = self.menuBar()
        file_menu = menu_bar.addMenu("Arkiv")
        debug_action = QAction("Visa Debugfönster", self); debug_action.triggered.connect(self.debug_window.show); file_menu.addAction(debug_action)
        file_menu.addSeparator()
        exit_action = QAction("Avsluta", self); exit_action.triggered.connect(self.close); file_menu.addAction(exit_action)

        themes_menu = menu_bar.addMenu("Teman")
        theme_group = QActionGroup(self)
        theme_group.setExclusive(True)
        
        saved_theme = self.settings.value("theme", "dark.qss")

        for file in sorted(os.listdir(self.styles_path)):
            if file.endswith(".qss"):
                theme_name = os.path.splitext(file)[0].capitalize()
                theme_action = QAction(theme_name, self, checkable=True)
                theme_action.setData(file)
                theme_action.triggered.connect(self.apply_theme)
                themes_menu.addAction(theme_action)
                theme_group.addAction(theme_action)
                if file == saved_theme:
                    theme_action.setChecked(True)

    def apply_theme(self):
        action = self.sender()
        if action and action.isChecked():
            file_name = action.data()
            try:
                with open(os.path.join(self.styles_path, file_name), "r") as f:
                    QApplication.instance().setStyleSheet(f.read())
                # Save the selected theme immediately
                self.settings.setValue("theme", file_name)
                self.log(f"Theme changed to {file_name}")
            except FileNotFoundError:
                self.log(f"Could not load theme: {file_name}")

    def setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        add_url_layout = QHBoxLayout()
        self.url_input = QLineEdit(); self.url_input.setPlaceholderText("Klistra in en video-URL här..."); self.add_url_button = QPushButton("Lägg till")
        add_url_layout.addWidget(self.url_input); add_url_layout.addWidget(self.add_url_button); main_layout.addLayout(add_url_layout)

        self.main_tabs = QTabWidget(); main_layout.addWidget(self.main_tabs)
        self.queue_widget = JobTableWidget(headers=["Status", "URL", "Framsteg", "Detaljer"]); self.main_tabs.addTab(self.queue_widget, "Kö")
        self.history_widget = JobTableWidget(headers=["Status", "URL", "Slutförd", "Detaljer"]); self.main_tabs.addTab(self.history_widget, "Historik")
        self.watchlist_widget = JobTableWidget(headers=["Titel", "URL", "Senast kollad"]); self.main_tabs.addTab(self.watchlist_widget, "Bevakningslista")

        self.settings_tabs = QTabWidget(); main_layout.addWidget(self.settings_tabs)
        self.setup_settings_tabs()


    def setup_settings_tabs(self):
        # --- Basic Settings Tab ---
        basic_tab = QWidget(); basic_layout = QFormLayout(basic_tab)
        self.parallel_downloads_spinbox = QSpinBox(); self.parallel_downloads_spinbox.setRange(1, 10); basic_layout.addRow("Parallella nedladdningar:", self.parallel_downloads_spinbox)
        self.output_dir_input = QLineEdit(); browse_button = QPushButton("Bläddra..."); browse_button.clicked.connect(self.select_output_directory)
        output_layout = QHBoxLayout(); output_layout.addWidget(self.output_dir_input); output_layout.addWidget(browse_button); basic_layout.addRow("Sökväg för nedladdning:", output_layout)
        self.filename_format_input = QLineEdit(); basic_layout.addRow("Filnamnsformat:", self.filename_format_input)
        self.check_force = QCheckBox("Skriv över befintliga filer"); self.check_subfolder = QCheckBox("Skapa undermapp för serier"); self.check_thumbnail = QCheckBox("Ladda ner miniatyrbild"); self.check_nfo = QCheckBox("Skapa NFO-fil"); self.check_verbose = QCheckBox("Utförlig output (verbose)")
        basic_layout.addRow(self.check_force); basic_layout.addRow(self.check_subfolder); basic_layout.addRow(self.check_thumbnail); basic_layout.addRow(self.check_nfo); basic_layout.addRow(self.check_verbose)
        self.settings_tabs.addTab(basic_tab, "Grundläggande")

        # --- Quality Tab ---
        quality_tab = QWidget(); quality_layout = QFormLayout(quality_tab)
        self.quality_input = QLineEdit(); self.quality_input.setPlaceholderText("t.ex. 720p, 1080p"); quality_layout.addRow("Kvalitet:", self.quality_input)
        self.resolution_input = QLineEdit(); self.resolution_input.setPlaceholderText("t.ex. 720, 1080"); quality_layout.addRow("Upplösning:", self.resolution_input)
        self.stream_priority_combo = QComboBox(); self.stream_priority_combo.addItems(["dash,hls,http", "hls,dash,http", "http,hls,dash"]); quality_layout.addRow("Strömprioritet:", self.stream_priority_combo)
        self.output_format_combo = QComboBox(); self.output_format_combo.addItems(["mp4", "mkv"]); quality_layout.addRow("Outputformat:", self.output_format_combo)
        self.check_only_audio = QCheckBox("Ladda endast ner ljud"); self.check_only_video = QCheckBox("Ladda endast ner video"); quality_layout.addRow(self.check_only_audio); quality_layout.addRow(self.check_only_video)
        self.settings_tabs.addTab(quality_tab, "Kvalitet")

        # --- Subtitles Tab ---
        subtitle_tab = QWidget(); subtitle_layout = QFormLayout(subtitle_tab)
        self.check_subtitle = QCheckBox("Ladda ner undertext"); self.check_merge_subtitle = QCheckBox("Slå ihop undertext med video"); self.check_all_subtitles = QCheckBox("Ladda ner alla undertextspråk"); self.check_require_subtitle = QCheckBox("Kräv undertext för nedladdning"); self.check_raw_subtitles = QCheckBox("Ladda ner undertexter i originalformat")
        subtitle_layout.addRow(self.check_subtitle); subtitle_layout.addRow(self.check_merge_subtitle); subtitle_layout.addRow(self.check_all_subtitles); subtitle_layout.addRow(self.check_require_subtitle); subtitle_layout.addRow(self.check_raw_subtitles)
        self.settings_tabs.addTab(subtitle_tab, "Undertexter")

        # --- All Episodes Tab ---
        all_ep_tab = QWidget(); all_ep_layout = QFormLayout(all_ep_tab)
        self.check_all_episodes = QCheckBox("Ladda ner alla avsnitt"); self.all_last_spinbox = QSpinBox(); self.all_last_spinbox.setPrefix("Ladda ner de senaste "); self.all_last_spinbox.setSuffix(" avsnitten"); self.all_last_spinbox.setSpecialValueText("Inaktiv"); self.all_last_spinbox.setMinimum(0); self.check_include_clips = QCheckBox("Inkludera klipp"); self.check_reverse_order = QCheckBox("Omvänd nedladdningsordning")
        all_ep_layout.addRow(self.check_all_episodes); all_ep_layout.addRow(self.all_last_spinbox); all_ep_layout.addRow(self.check_include_clips); all_ep_layout.addRow(self.check_reverse_order)
        self.settings_tabs.addTab(all_ep_tab, "Alla Avsnitt")

        # --- Advanced Tab ---
        advanced_tab = QWidget(); advanced_layout = QFormLayout(advanced_tab)
        self.username_input = QLineEdit(); advanced_layout.addRow("Användarnamn:", self.username_input); self.password_input = QLineEdit(); self.password_input.setEchoMode(QLineEdit.EchoMode.Password); advanced_layout.addRow("Lösenord:", self.password_input); self.token_input = QLineEdit(); self.token_input.setPlaceholderText("Ange token..."); advanced_layout.addRow("Token:", self.token_input); self.proxy_input = QLineEdit(); self.proxy_input.setPlaceholderText("socks5://127.0.0.1:1080/"); advanced_layout.addRow("Proxy:", self.proxy_input); self.exclude_input = QLineEdit(); self.exclude_input.setPlaceholderText("ord1,ord2,..."); advanced_layout.addRow("Exkludera ord:", self.exclude_input); self.check_no_ssl_verify = QCheckBox("Verifiera inte SSL-certifikat"); advanced_layout.addRow(self.check_no_ssl_verify)
        self.settings_tabs.addTab(advanced_tab, "Avancerat")

        # --- Post-processing Tab ---
        post_tab = QWidget(); post_layout = QFormLayout(post_tab)
        self.check_no_remux = QCheckBox("Remuxa inte till MP4"); self.check_no_merge = QCheckBox("Slå inte ihop filer"); self.check_no_postprocess = QCheckBox("Inaktivera efterbehandling"); self.check_keep_original = QCheckBox("Behåll originalfiler"); self.check_chapters = QCheckBox("Ladda ner kapitel")
        post_layout.addRow(self.check_no_remux); post_layout.addRow(self.check_no_merge); post_layout.addRow(self.check_no_postprocess); post_layout.addRow(self.check_keep_original); post_layout.addRow(self.check_chapters)
        self.settings_tabs.addTab(post_tab, "Efterbehandling")

    def get_current_settings(self):
        args = []
        if self.check_force.isChecked(): args.append("--force")
        if self.check_subfolder.isChecked(): args.append("--subfolder")
        if self.check_thumbnail.isChecked(): args.append("--thumbnail")
        if self.check_nfo.isChecked(): args.append("--nfo")
        if self.check_verbose.isChecked(): args.append("--verbose")
        if self.filename_format_input.text(): args.extend(["--filename", self.filename_format_input.text()])
        if self.quality_input.text(): args.extend(["--quality", self.quality_input.text()])
        if self.resolution_input.text(): args.extend(["--resolution", self.resolution_input.text()])
        args.extend(["--stream-priority", self.stream_priority_combo.currentText()])
        args.extend(["--output-format", self.output_format_combo.currentText()])
        if self.check_only_audio.isChecked(): args.append("--only-audio")
        if self.check_only_video.isChecked(): args.append("--only-video")
        if self.check_subtitle.isChecked(): args.append("--subtitle")
        if self.check_merge_subtitle.isChecked(): args.append("--merge-subtitle")
        if self.check_all_subtitles.isChecked(): args.append("--all-subtitles")
        if self.check_require_subtitle.isChecked(): args.append("--require-subtitle")
        if self.check_raw_subtitles.isChecked(): args.append("--raw-subtitles")
        if self.check_all_episodes.isChecked(): args.append("--all-episodes")
        if self.all_last_spinbox.value() > 0: args.extend(["--all-last", str(self.all_last_spinbox.value())])
        if self.check_include_clips.isChecked(): args.append("--include-clips")
        if self.check_reverse_order.isChecked(): args.append("--reverse")
        if self.username_input.text(): args.extend(["--username", self.username_input.text()])
        if self.password_input.text(): args.extend(["--password", self.password_input.text()])
        if self.token_input.text(): args.extend(["--token", self.token_input.text()])
        if self.proxy_input.text(): args.extend(["--proxy", self.proxy_input.text()])
        if self.exclude_input.text(): args.extend(["--exclude", self.exclude_input.text()])
        if self.check_no_ssl_verify.isChecked(): args.append("--dont-verify-ssl-cert")
        if self.check_no_remux.isChecked(): args.append("--no-remux")
        if self.check_no_merge.isChecked(): args.append("--no-merge")
        if self.check_no_postprocess.isChecked(): args.append("--no-postprocess")
        if self.check_keep_original.isChecked(): args.append("--keep-original")
        if self.check_chapters.isChecked(): args.append("--chapters")
        return args

    def setup_connections(self):
        self.process_manager.progress_updated.connect(self.update_job_progress)
        self.process_manager.process_finished.connect(self.handle_job_finished)
        self.process_manager.output_received.connect(self.update_job_details)
        self.log_message.connect(self.debug_window.add_log)
        self.process_manager.log_message.connect(self.debug_window.add_log)
        self.add_url_button.clicked.connect(self.add_url_from_input)
        self.url_input.returnPressed.connect(self.add_url_from_input)

    def log(self, message):
        print(message)
        self.log_message.emit(message)

    def save_settings(self):
        """Saves all UI settings."""
        self.log("Saving settings...")
        self.settings.setValue("geometry", self.saveGeometry())
        # Basic
        self.settings.setValue("parallel_downloads", self.parallel_downloads_spinbox.value())
        self.settings.setValue("output_dir", self.output_dir_input.text())
        self.settings.setValue("filename_format", self.filename_format_input.text())
        self.settings.setValue("force_overwrite", self.check_force.isChecked())
        self.settings.setValue("create_subfolder", self.check_subfolder.isChecked())
        self.settings.setValue("download_thumbnail", self.check_thumbnail.isChecked())
        self.settings.setValue("create_nfo", self.check_nfo.isChecked())
        self.settings.setValue("verbose_output", self.check_verbose.isChecked())
        # Quality
        self.settings.setValue("quality", self.quality_input.text())
        self.settings.setValue("resolution", self.resolution_input.text())
        self.settings.setValue("stream_priority", self.stream_priority_combo.currentText())
        self.settings.setValue("output_format", self.output_format_combo.currentText())
        self.settings.setValue("only_audio", self.check_only_audio.isChecked())
        self.settings.setValue("only_video", self.check_only_video.isChecked())
        # Subtitles
        self.settings.setValue("download_subtitle", self.check_subtitle.isChecked())
        self.settings.setValue("merge_subtitle", self.check_merge_subtitle.isChecked())
        self.settings.setValue("all_subtitles", self.check_all_subtitles.isChecked())
        self.settings.setValue("require_subtitle", self.check_require_subtitle.isChecked())
        self.settings.setValue("raw_subtitles", self.check_raw_subtitles.isChecked())
        # All Episodes
        self.settings.setValue("all_episodes", self.check_all_episodes.isChecked())
        self.settings.setValue("all_last", self.all_last_spinbox.value())
        self.settings.setValue("include_clips", self.check_include_clips.isChecked())
        self.settings.setValue("reverse_order", self.check_reverse_order.isChecked())
        # Advanced
        self.settings.setValue("username", self.username_input.text())
        self.settings.setValue("password", self.password_input.text())
        self.settings.setValue("token", self.token_input.text())
        self.settings.setValue("proxy", self.proxy_input.text())
        self.settings.setValue("exclude", self.exclude_input.text())
        self.settings.setValue("no_ssl_verify", self.check_no_ssl_verify.isChecked())
        # Post-processing
        self.settings.setValue("no_remux", self.check_no_remux.isChecked())
        self.settings.setValue("no_merge", self.check_no_merge.isChecked())
        self.settings.setValue("no_postprocess", self.check_no_postprocess.isChecked())
        self.settings.setValue("keep_original", self.check_keep_original.isChecked())
        self.settings.setValue("chapters", self.check_chapters.isChecked())

    def load_settings(self):
        """Loads all UI settings."""
        self.log("Loading settings...")
        if self.settings.value("geometry"):
            self.restoreGeometry(self.settings.value("geometry"))
        # Basic
        default_path = os.path.join(os.path.expanduser("~"), "Downloads")
        if not os.path.exists(default_path): os.makedirs(default_path)
        self.parallel_downloads_spinbox.setValue(self.settings.value("parallel_downloads", 2, type=int))
        self.output_dir_input.setText(self.settings.value("output_dir", default_path))
        default_format = "{title}.s{season}e{episode}.{episodename}-{id}-{service}.{ext}"
        self.filename_format_input.setText(self.settings.value("filename_format", default_format))
        self.check_force.setChecked(self.settings.value("force_overwrite", False, type=bool))
        self.check_subfolder.setChecked(self.settings.value("create_subfolder", False, type=bool))
        self.check_thumbnail.setChecked(self.settings.value("download_thumbnail", False, type=bool))
        self.check_nfo.setChecked(self.settings.value("create_nfo", False, type=bool))
        self.check_verbose.setChecked(self.settings.value("verbose_output", False, type=bool))
        # Quality
        self.quality_input.setText(self.settings.value("quality", ""))
        self.resolution_input.setText(self.settings.value("resolution", ""))
        self.stream_priority_combo.setCurrentText(self.settings.value("stream_priority", "dash,hls,http"))
        self.output_format_combo.setCurrentText(self.settings.value("output_format", "mp4"))
        self.check_only_audio.setChecked(self.settings.value("only_audio", False, type=bool))
        self.check_only_video.setChecked(self.settings.value("only_video", False, type=bool))
        # Subtitles
        self.check_subtitle.setChecked(self.settings.value("download_subtitle", False, type=bool))
        self.check_merge_subtitle.setChecked(self.settings.value("merge_subtitle", False, type=bool))
        self.check_all_subtitles.setChecked(self.settings.value("all_subtitles", False, type=bool))
        self.check_require_subtitle.setChecked(self.settings.value("require_subtitle", False, type=bool))
        self.check_raw_subtitles.setChecked(self.settings.value("raw_subtitles", False, type=bool))
        # All Episodes
        self.check_all_episodes.setChecked(self.settings.value("all_episodes", False, type=bool))
        self.all_last_spinbox.setValue(self.settings.value("all_last", 0, type=int))
        self.check_include_clips.setChecked(self.settings.value("include_clips", False, type=bool))
        self.check_reverse_order.setChecked(self.settings.value("reverse_order", False, type=bool))
        # Advanced
        self.username_input.setText(self.settings.value("username", ""))
        self.password_input.setText(self.settings.value("password", ""))
        self.token_input.setText(self.settings.value("token", ""))
        self.proxy_input.setText(self.settings.value("proxy", ""))
        self.exclude_input.setText(self.settings.value("exclude", ""))
        self.check_no_ssl_verify.setChecked(self.settings.value("no_ssl_verify", False, type=bool))
        # Post-processing
        self.check_no_remux.setChecked(self.settings.value("no_remux", False, type=bool))
        self.check_no_merge.setChecked(self.settings.value("no_merge", False, type=bool))
        self.check_no_postprocess.setChecked(self.settings.value("no_postprocess", False, type=bool))
        self.check_keep_original.setChecked(self.settings.value("keep_original", False, type=bool))
        self.check_chapters.setChecked(self.settings.value("chapters", False, type=bool))

    def closeEvent(self, event):
        """Saves settings before closing."""
        self.save_settings()
        self.log("Stänger programmet...")
        event.accept()

    # --- Other methods remain unchanged ---
    def check_system_dependencies(self):
        deps = check_dependencies(); missing = [n for n, f in deps.items() if not f]
        if missing: QMessageBox.warning(self, "Beroenden saknas", f"Varning: Följande saknas i PATH:\n\n{', '.join(missing)}")
    def add_url_to_queue(self, url_str):
        output_path = self.output_dir_input.text()
        if not os.path.isdir(output_path): QMessageBox.warning(self, "Ogiltig sökväg", "Sökvägen för nedladdningar är ogiltig."); return
        job = DownloadJob(url=url_str, output_path=output_path); self.download_queue[job.job_id] = job
        table = self.queue_widget.table; row_position = table.rowCount(); table.insertRow(row_position)
        status_item = QTableWidgetItem(job.status.value); status_item.setData(Qt.ItemDataRole.UserRole, job.job_id); table.setItem(row_position, 0, status_item)
        table.setItem(row_position, 1, QTableWidgetItem(job.url)); table.setItem(row_position, 2, QTableWidgetItem(f"{job.progress}%")); table.setItem(row_position, 3, QTableWidgetItem(job.details))
        self.log(f"Added to queue: {url_str}"); self.start_queued_downloads()
    def start_queued_downloads(self):
        max_concurrent = self.parallel_downloads_spinbox.value(); currently_running = self.process_manager.get_active_download_count()
        self.log(f"Checking queue... Running: {currently_running}, Max: {max_concurrent}")
        for _ in range(max_concurrent - currently_running):
            job_to_start = next((job for job in self.download_queue.values() if job.status == JobStatus.QUEUED), None)
            if job_to_start:
                self.log(f"Starting job {job_to_start.job_id[:8]} for URL: {job_to_start.url}")
                job_to_start.status = JobStatus.DOWNLOADING; self.update_job_status_in_table(job_to_start.job_id, job_to_start.status)
                settings_args = self.get_current_settings(); self.process_manager.start_download(job_to_start, settings_args)
            else: self.log("No more queued jobs to start."); break
    def handle_job_finished(self, job_id, success, message):
        if job_id in self.download_queue:
            job = self.download_queue.pop(job_id)
            job.status = JobStatus.COMPLETED if success else JobStatus.FAILED; job.details = message
            self.download_history[job_id] = job
            table = self.queue_widget.table
            for row in range(table.rowCount()):
                if table.item(row, 0) and table.item(row, 0).data(Qt.ItemDataRole.UserRole) == job_id: table.removeRow(row); break
            hist_table = self.history_widget.table; row_pos = hist_table.rowCount(); hist_table.insertRow(row_pos)
            hist_table.setItem(row_pos, 0, QTableWidgetItem(job.status.value)); hist_table.setItem(row_pos, 1, QTableWidgetItem(job.url)); hist_table.setItem(row_pos, 2, QTableWidgetItem("Nyss")); hist_table.setItem(row_pos, 3, QTableWidgetItem(job.details))
            self.show_notification("Slutförd" if success else "Misslyckades", f"{job.url}")
            self.start_queued_downloads()
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls(): event.acceptProposedAction()
    def dropEvent(self, event):
        for url in event.mimeData().urls(): self.add_url_to_queue(url.toString())
    def monitor_clipboard(self):
        text = self.clipboard.text()
        if text and text != self.last_clipboard_text:
            self.last_clipboard_text = text
            if text.startswith("http"):
                if QMessageBox.question(self, "URL upptäckt", f"Lägg till i kö?\n\n{text}", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes: self.add_url_to_queue(text)
    def add_url_from_input(self):
        url_text = self.url_input.text().strip()
        if url_text: self.add_url_to_queue(url_text); self.url_input.clear()
    def select_output_directory(self):
        directory = QFileDialog.getExistingDirectory(self, "Välj mapp", os.path.expanduser("~"))
        if directory: self.output_dir_input.setText(directory)
    def show_notification(self, title, message):
        self.tray_icon.showMessage(title, message, QSystemTrayIcon.MessageIcon.Information, 3000)
    def update_job_status_in_table(self, job_id, status):
        table = self.queue_widget.table
        for row in range(table.rowCount()):
            if table.item(row, 0) and table.item(row, 0).data(Qt.ItemDataRole.UserRole) == job_id: table.item(row, 0).setText(status.value); break
    def update_job_progress(self, job_id, progress):
        table = self.queue_widget.table
        for row in range(table.rowCount()):
            if table.item(row, 0) and table.item(row, 0).data(Qt.ItemDataRole.UserRole) == job_id: table.item(row, 2).setText(f"{progress}%"); break
    def update_job_details(self, job_id, line):
        table = self.queue_widget.table
        for row in range(table.rowCount()):
            if table.item(row, 0) and table.item(row, 0).data(Qt.ItemDataRole.UserRole) == job_id: table.item(row, 3).setText(line); break
