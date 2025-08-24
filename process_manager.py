# process_manager.py
import re
from PyQt6.QtCore import QObject, pyqtSignal, QProcess

class ProcessManager(QObject):
    """Manages running and parsing output from multiple svtplay-dl QProcess instances."""
    
    progress_updated = pyqtSignal(str, int)
    process_finished = pyqtSignal(str, bool, str)
    output_received = pyqtSignal(str, str)
    log_message = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.active_processes = {} # Key: job_id, Value: [QProcess, has_error_flag]

    def get_active_download_count(self):
        return len(self.active_processes)

    def start_download(self, job, settings_args):
        job_id = job.job_id
        
        process = QProcess()
        process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)

        process.readyReadStandardOutput.connect(
            lambda p=process, jid=job_id: self.handle_merged_output(p, jid)
        )
        process.finished.connect(
            lambda exit_code, exit_status, jid=job_id: self.handle_finish(jid, exit_code, exit_status)
        )
        
        command = ["svtplay-dl"]
        command.extend(settings_args)
        command.extend(["--output", job.output_path])
        command.append(job.url)
        
        log_str = f"[{job_id[:8]}] Executing: {' '.join(command)}"
        self.log_message.emit(log_str)
        
        # Store both the process and a flag to track errors
        self.active_processes[job_id] = [process, False] 
        process.start("svtplay-dl", command[1:])

    def stop_process(self, job_id):
        if job_id in self.active_processes:
            self.active_processes[job_id][0].terminate()

    def handle_merged_output(self, process, job_id):
        data = process.readAllStandardOutput().data().decode(errors='ignore')
        
        for chunk in data.strip().split('\n'):
            line = chunk.split('\r')[-1].strip()
            if not line:
                continue
            
            self.log_message.emit(f"[{job_id[:8]}] {line}")
            self.output_received.emit(job_id, line)

            # --- NEW: Check for explicit errors in the output ---
            if "error:" in line.lower() or "err:" in line.lower():
                if job_id in self.active_processes:
                    self.active_processes[job_id][1] = True # Set error flag to True

            match_parts = re.search(r'\[(\d+)/(\d+)\]', line)
            if match_parts:
                try:
                    current, total = int(match_parts.group(1)), int(match_parts.group(2))
                    if total > 0:
                        progress = int((current / total) * 100)
                        self.progress_updated.emit(job_id, progress)
                except (ValueError, ZeroDivisionError):
                    pass
            else:
                match_percent = re.search(r'(\d{1,2}(?:\.\d+)?)\%', line)
                if match_percent:
                    progress = int(float(match_percent.group(1)))
                    self.progress_updated.emit(job_id, progress)

    def handle_finish(self, job_id, exit_code, exit_status):
        if job_id not in self.active_processes:
            return

        process, has_error = self.active_processes.pop(job_id)

        # --- UPDATED SUCCESS LOGIC ---
        # A job is only successful if the exit code is 0, it exited normally,
        # AND we haven't detected any "ERROR:" strings in its output.
        clean_exit = (exit_code == 0 and exit_status == QProcess.ExitStatus.NormalExit)
        success = clean_exit and not has_error

        message = "Nedladdning slutförd."
        if not success:
            if has_error:
                message = "Ett fel upptäcktes i outputen."
            elif not clean_exit:
                 message = f"Processen avslutades oväntat (kod {exit_code})."

        self.log_message.emit(f"[{job_id[:8]}] Process finished. Clean Exit: {clean_exit}, Has Error Flag: {has_error}, Final Success: {success}")
        
        if success:
            self.progress_updated.emit(job_id, 100)

        self.process_finished.emit(job_id, success, message)
