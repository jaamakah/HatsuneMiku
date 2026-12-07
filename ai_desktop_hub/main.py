from __future__ import annotations
import sys
from PySide6.QtWidgets import QApplication, QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QMessageBox
from PySide6.QtGui import QIcon
from pathlib import Path
from PySide6.QtCore import Qt
from ai_desktop_hub.config import APP_NAME, APP_VERSION, DB_PATH
from ai_desktop_hub.services.database import Database
from ai_desktop_hub.services.gemini_client import GeminiClient
from ai_desktop_hub.services.voice import SpeechOutput
from ai_desktop_hub.ui.main_window import MainWindow, STYLE
from ai_desktop_hub.ui.widgets import DynamicIsland
from ai_desktop_hub.ui.onboarding import WelcomeDialog

class LocalLoginDialog(QDialog):
    """Single-device local account gate. No email or cloud identity provider."""
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.setWindowTitle("Hatsune Miku · Local Account")
        self.setFixedWidth(420)
        self.setStyleSheet("QDialog{background:#10171D;color:#EAF4F5;} QLabel{color:#EAF4F5;font-family:'Segoe UI';} QLineEdit{background:#111B21;color:#F4FBFC;border:1px solid #31545A;border-radius:13px;padding:12px;} QPushButton{background:#39C9C6;color:#062326;border:0;border-radius:14px;padding:11px 18px;font-weight:800;} QPushButton:hover{background:#8CF1E8;}")
        layout=QVBoxLayout(self); layout.setContentsMargins(28,26,28,26); layout.setSpacing(13)
        title=QLabel("HATSUNE MIKU"); title.setStyleSheet("font-size:22px;font-weight:900;color:#8CF1E8;letter-spacing:1px;"); title.setAlignment(Qt.AlignmentFlag.AlignCenter); layout.addWidget(title)
        self.first_run = not db.local_account_exists()
        subtitle = "Create your local account" if self.first_run else "Welcome back"
        info=QLabel(subtitle + " · Your account stays on this device."); info.setAlignment(Qt.AlignmentFlag.AlignCenter); layout.addWidget(info)
        self.username=QLineEdit(); self.username.setPlaceholderText("Username"); self.username.setMaxLength(32); layout.addWidget(self.username)
        self.password=QLineEdit(); self.password.setPlaceholderText("Password"); self.password.setEchoMode(QLineEdit.EchoMode.Password); layout.addWidget(self.password)
        self.confirm=None
        if self.first_run:
            self.confirm=QLineEdit(); self.confirm.setPlaceholderText("Confirm password"); self.confirm.setEchoMode(QLineEdit.EchoMode.Password); layout.addWidget(self.confirm)
        self.error=QLabel(""); self.error.setStyleSheet("color:#F09AA7;"); self.error.setWordWrap(True); layout.addWidget(self.error)
        actions=QHBoxLayout(); actions.addStretch(1)
        self.submit=QPushButton("Create account" if self.first_run else "Log in"); self.submit.clicked.connect(self.submit_login); actions.addWidget(self.submit); layout.addLayout(actions)
        if not self.first_run:
            self.forgot=QPushButton("Forgot username or password?")
            self.forgot.setStyleSheet("QPushButton{background:transparent;color:#8CEBE4;border:0;text-decoration:underline;padding:4px;}")
            self.forgot.clicked.connect(self.recover_local_account); layout.addWidget(self.forgot, 0, Qt.AlignmentFlag.AlignCenter)
        self.password.returnPressed.connect(self.submit_login)
        self.username.setFocus()

    def recover_local_account(self):
        if not self.db.local_account_exists():
            QMessageBox.information(self, "Local recovery", "No local account is saved on this device.")
            return
        username = self.db.local_account_username()
        dlg = QDialog(self); dlg.setWindowTitle("Recover local account"); dlg.setFixedWidth(390)
        dlg.setStyleSheet(self.styleSheet())
        box = QVBoxLayout(dlg); box.setContentsMargins(22,20,22,20); box.setSpacing(12)
        title = QLabel("Your saved local username"); title.setAlignment(Qt.AlignmentFlag.AlignCenter); box.addWidget(title)
        user = QLineEdit(username); user.setReadOnly(True); box.addWidget(user)
        note = QLabel("The old password cannot be displayed. Set a new password on this device."); note.setWordWrap(True); box.addWidget(note)
        newp = QLineEdit(); newp.setPlaceholderText("New password · at least 8 characters"); newp.setEchoMode(QLineEdit.EchoMode.Password); box.addWidget(newp)
        confirm = QLineEdit(); confirm.setPlaceholderText("Confirm new password"); confirm.setEchoMode(QLineEdit.EchoMode.Password); box.addWidget(confirm)
        save = QPushButton("Reset password"); box.addWidget(save)
        def do_reset():
            if newp.text() != confirm.text():
                QMessageBox.warning(dlg, "Password mismatch", "The passwords do not match."); return
            try:
                self.db.reset_local_account_password(newp.text())
                self.username.setText(username); self.password.clear()
                QMessageBox.information(dlg, "Password updated", "Your local password has been reset. Sign in with the saved username and new password.")
                dlg.accept()
            except Exception as exc:
                QMessageBox.warning(dlg, "Could not reset password", str(exc))
        save.clicked.connect(do_reset); dlg.exec()

    def submit_login(self):
        username=self.username.text().strip(); password=self.password.text()
        try:
            if self.first_run:
                if self.confirm.text() != password:
                    raise ValueError("The passwords do not match.")
                self.db.create_local_account(username,password)
            elif not self.db.verify_local_account(username,password):
                raise ValueError("Incorrect username or password.")
            self.accept()
        except Exception as exc:
            self.error.setText(str(exc))


def main():
    app=QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("AI Desktop Hub")
    icon_path = Path(__file__).resolve().parent / "assets" / "hatsune_miku_full.png"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    app.setQuitOnLastWindowClosed(False)
    db=Database(DB_PATH)
    if db.get_setting("welcome_intro_completed", "0") != "1":
        video_path = Path(__file__).resolve().parent / "assets" / "welcome_miku.mp4"
        welcome = WelcomeDialog(video_path)
        if welcome.exec() != QDialog.DialogCode.Accepted:
            return
        db.set_setting("welcome_intro_completed", "1")
    # Persist the authenticated state locally so returning users go straight to Home.
    # The flag is stored in the same SQLite database as the local account.
    if db.get_setting("local_session_authenticated", "0") != "1":
        login = LocalLoginDialog(db)
        if login.exec() != QDialog.DialogCode.Accepted:
            return
        db.set_setting("local_session_authenticated", "1")
    # The key is deliberately read from the environment by GeminiClient; it is never
    # stored in the app database or bundled into the Windows executable.
    client=GeminiClient()
    speaker=SpeechOutput()
    window=MainWindow(db,client,speaker)
    speaker.error.connect(window.on_speech_error, Qt.ConnectionType.QueuedConnection)
    speaker.status.connect(window.on_speech_status, Qt.ConnectionType.QueuedConnection)
    island=DynamicIsland()
    def show_window():
        if window.isVisible() and not window.isMinimized():
            window.hide()
        else:
            window.showNormal(); window.raise_(); window.activateWindow()
    island.activated.connect(show_window)
    # Keep the island and dashboard on the same media/timer state.
    island.media_requested.connect(window.control_media)
    island.quick_action_requested.connect(window.handle_island_quick_action)
    island.timer_requested.connect(window.handle_island_timer_action)
    island.message_requested.connect(window.handle_island_message)
    island.voice_requested.connect(window.toggle_island_voice)
    island.attachment_requested.connect(window.attach_file_from_island)
    island.set_language(db.get_setting("ui_language", "en"))
    island.set_outfit(db.get_setting("orb_outfit", "classic"))
    window.island_widget = island
    def quit_app():
        island.close()
        speaker.stop()
        speaker.close()
        window._allow_close = True
        window.close()
        app.quit()
    island.quit_requested.connect(quit_app)
    window.island_callback=show_window
    window.island_widget=island
    island.place_top_center(); island.show()
    # Closing the dashboard leaves the island running. Full exit is available from the tray menu or the island right-click menu.
    try:
        from PySide6.QtWidgets import QSystemTrayIcon, QMenu
        from PySide6.QtGui import QAction
        if QSystemTrayIcon.isSystemTrayAvailable():
            tray=QSystemTrayIcon(window)
            from PySide6.QtWidgets import QStyle
            tray.setIcon(app.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon))
            tray.setToolTip(APP_NAME)
            menu=QMenu()
            show_action=QAction("إظهار Hatsune Miku",tray); show_action.triggered.connect(lambda:(window.showNormal(),window.raise_(),window.activateWindow()))
            exit_action=QAction("خروج كامل",tray)
            exit_action.triggered.connect(quit_app)
            menu.addAction(show_action); menu.addSeparator(); menu.addAction(exit_action)
            tray.setContextMenu(menu); tray.show()
    except Exception:
        pass
    sys.exit(app.exec())

if __name__=="__main__": main()
