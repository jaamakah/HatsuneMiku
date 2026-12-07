from __future__ import annotations

from pathlib import Path
from PySide6.QtCore import Qt, QUrl
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTextBrowser,
    QLineEdit, QMessageBox, QFrame, QWidget
)

ENGLISH_INTRO = """Welcome to Hatsune Miku — Your Personal AI Desktop Companion\n\nHatsune Miku brings an AI companion directly to your Windows desktop. You can chat naturally, ask questions, work with documents, use voice conversations, and request help with supported desktop tasks from one focused workspace.\n\nAI Conversation\nWrite a message and Miku will respond with explanations, ideas, summaries, translations, and help with everyday tasks. Your conversation history can be stored locally on this computer.\n\nVoice and Live Conversation\nUse the microphone for voice input or start Gemini Live for a continuous two-way voice session. Microphone and live features start only when you activate them. You can interrupt the assistant while it is speaking.\n\nFiles and Documents\nUse the plus button to attach supported files to a conversation. Depending on file type, Miku can help summarize, explain, extract information, or answer questions about the selected document.\n\nScreen Sharing\nWhen you explicitly start Screen Share during a Live session, the application can send periodic screen frames so Miku can understand the shared screen. Stop sharing whenever you want.\n\nDesktop Assistance\nMiku can help with supported Windows actions, launch apps and websites, and provide system information. Sensitive or consequential actions require confirmation.\n\nPersonal Workspace\nThe application includes tools such as tasks, a focus timer, system statistics, saved knowledge, application shortcuts, and settings. Availability depends on the installed components and your Windows environment.\n\nPrivacy and Local Storage\nYour local account and application database are stored on this device. The application does not use email registration. Some AI features use Google Gemini and require an internet connection; messages, selected attachments, voice, or screen frames are sent to the relevant service only when you activate those features. Do not include passwords or other secrets in prompts.\n\nGetting Started\nAfter reading this introduction, type the access word shown below exactly as: sneeks\nThen continue to create your local account or sign in."""

ARABIC_INTRO = """مرحبا بك في Hatsune Miku مساعدك الشخصي للذكاء الاصطناعي على الكمبيوتر\n\nيقدم لك التطبيق مساعدا ذكيا داخل Windows يمكنك من خلاله إجراء المحادثات وطرح الاسئلة والعمل مع المستندات واستخدام الصوت وطلب المساعدة في بعض مهام الكمبيوتر من واجهة واحدة\n\nالمحادثة مع الذكاء الاصطناعي\nاكتب رسالتك وستساعدك ميكو في الشرح والتلخيص والترجمة والافكار والمهام اليومية ويمكن حفظ سجل المحادثات محليا على هذا الجهاز\n\nالصوت والمحادثة المباشرة\nيمكنك استخدام الميكروفون لارسال رسالة صوتية او تشغيل Gemini Live لاجراء محادثة صوتية مستمرة ولا يبدأ استخدام الميكروفون او الصوت المباشر الا عند تفعيلك لهما\n\nالملفات والمستندات\nاستخدم زر الزائد لاضافة الملفات المدعومة الى المحادثة ويمكن لميكو المساعدة في تلخيص المستندات وشرحها واستخراج المعلومات والاجابة عن الاسئلة المتعلقة بها بحسب نوع الملف\n\nمشاركة الشاشة\nعند تشغيل مشاركة الشاشة اثناء جلسة Live يمكن ارسال لقطات دورية من الشاشة حتى تتمكن ميكو من فهم ما تعرضه ويمكنك ايقاف المشاركة في اي وقت\n\nمساعدة الكمبيوتر\nتستطيع ميكو المساعدة في بعض مهام Windows وفتح التطبيقات والمواقع وعرض معلومات النظام وتتطلب الاجراءات الحساسة او المؤثرة موافقتك\n\nمساحة العمل الشخصية\nيتضمن التطبيق ادوات مثل المهام ومؤقت التركيز واحصائيات النظام وقاعدة المعرفة والاختصارات والاعدادات وقد يختلف توفر بعض الميزات حسب مكونات جهازك\n\nالخصوصية والتخزين المحلي\nيتم حفظ الحساب المحلي وقاعدة بيانات التطبيق على هذا الجهاز ولا يتطلب التطبيق بريدا الكترونيا للتسجيل وبعض ميزات الذكاء الاصطناعي تستخدم Google Gemini وتتطلب اتصالا بالانترنت ولا ترسل الرسائل او الملفات او الصوت او صور الشاشة الى الخدمة المعنية الا عند تفعيلك لهذه الميزات\n\nالبدء\nبعد قراءة هذا التعريف اكتب كلمة المتابعة التالية كما هي تماما\nsneeks\nثم انتقل الى انشاء حساب محلي او تسجيل الدخول"""

class WelcomeDialog(QDialog):
    def __init__(self, video_path: Path, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Welcome to Hatsune Miku")
        self.setMinimumSize(820, 640)
        self.setModal(True)
        self.setStyleSheet("QDialog{background:#10171D;color:#EAF4F5;} QLabel{color:#EAF4F5;} QPushButton{background:#1A3035;color:#D8FFFA;border:1px solid #31565B;border-radius:16px;padding:10px 18px;font-weight:700;} QPushButton#primary{background:#39C9C6;color:#062326;border:0;} QLineEdit{background:#111B21;color:#F4FBFC;border:1px solid #31545A;border-radius:13px;padding:12px;} QTextBrowser{background:#111B21;color:#EAF4F5;border:1px solid #263B40;border-radius:16px;padding:14px;}")
        root=QVBoxLayout(self); root.setContentsMargins(24,22,24,22); root.setSpacing(12)
        title=QLabel("HATSUNE MIKU · WELCOME"); title.setAlignment(Qt.AlignmentFlag.AlignCenter); title.setStyleSheet("font-size:21px;font-weight:900;color:#8CF1E8;letter-spacing:1px;"); root.addWidget(title)
        self.video_host=QFrame(); self.video_host.setStyleSheet("QFrame{background:#080D12;border:1px solid #285B5D;border-radius:18px;}"); self.video_host.setMinimumHeight(230)
        vh=QVBoxLayout(self.video_host); vh.setContentsMargins(4,4,4,4)
        self.video_note=QLabel("Welcome video"); self.video_note.setAlignment(Qt.AlignmentFlag.AlignCenter); self.video_note.setStyleSheet("color:#8CEBE4;font-size:14px;"); vh.addWidget(self.video_note)
        root.addWidget(self.video_host)
        self.player=None
        try:
            from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
            from PySide6.QtMultimediaWidgets import QVideoWidget
            if video_path.exists():
                self.video_note.hide(); video=QVideoWidget(); vh.addWidget(video)
                self.player=QMediaPlayer(self); audio=QAudioOutput(self); audio.setVolume(0.55); self.player.setAudioOutput(audio); self.player.setVideoOutput(video); self.player.setSource(QUrl.fromLocalFile(str(video_path))); self.player.mediaStatusChanged.connect(self._media_status); self.player.play()
        except Exception:
            self.video_note.setText("Welcome video is included in the project. Press Continue to read the introduction.")
        langrow=QHBoxLayout(); langrow.addWidget(QLabel("Introduction language")); langrow.addStretch(1)
        self.lang_button=QPushButton("العربية"); self.lang_button.clicked.connect(self.toggle_language); langrow.addWidget(self.lang_button); root.addLayout(langrow)
        self.text=QTextBrowser(); self.text.setOpenExternalLinks(False); self.is_ar=False; self.text.setPlainText(ENGLISH_INTRO); root.addWidget(self.text,1)
        prompt=QLabel("Type the access word to continue:  sneeks"); prompt.setStyleSheet("color:#8CEBE4;font-weight:700;"); root.addWidget(prompt)
        self.keyword=QLineEdit(); self.keyword.setPlaceholderText("Type sneeks here"); self.keyword.setMaxLength(30); root.addWidget(self.keyword)
        actions=QHBoxLayout(); actions.addStretch(1)
        skip=QPushButton("Skip video"); skip.clicked.connect(self.skip_video); actions.addWidget(skip)
        self.continue_button=QPushButton("Continue"); self.continue_button.setObjectName("primary"); self.continue_button.clicked.connect(self.continue_onboarding); actions.addWidget(self.continue_button); root.addLayout(actions)

    def _media_status(self, status):
        try:
            from PySide6.QtMultimedia import QMediaPlayer
            if status == QMediaPlayer.MediaStatus.EndOfMedia:
                self.video_note.setText("Welcome to Hatsune Miku")
        except Exception: pass

    def skip_video(self):
        if self.player: self.player.stop()
        self.video_note.setText("Welcome to Hatsune Miku")

    def toggle_language(self):
        self.is_ar=not self.is_ar; self.text.setPlainText(ARABIC_INTRO if self.is_ar else ENGLISH_INTRO); self.lang_button.setText("English" if self.is_ar else "العربية")

    def continue_onboarding(self):
        if self.keyword.text().strip().casefold() != "sneeks":
            QMessageBox.warning(self,"Access word required","Please type the exact word: sneeks")
            return
        if self.player: self.player.stop()
        self.accept()

    def closeEvent(self,event):
        if self.player: self.player.stop()
        super().closeEvent(event)
