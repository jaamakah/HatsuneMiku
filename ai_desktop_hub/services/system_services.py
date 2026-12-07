from __future__ import annotations
import os
import json
import re
import shutil
from difflib import SequenceMatcher
import subprocess
import webbrowser
import time
import unicodedata
from urllib.parse import quote_plus
from pathlib import Path
from typing import Callable
import psutil

class WindowsActions:
    """A deliberately constrained action broker; never executes model-generated shell text."""
    _start_menu_shortcuts_cache = None
    _start_menu_cache_at = 0.0
    _start_apps_cache = None
    _start_apps_cache_at = 0.0
    @staticmethod
    def media_action(action: str):
        """Send standard Windows media keys to the active media session."""
        if os.name != "nt":
            raise RuntimeError("التحكم بالموسيقى عبر Windows Media Keys مدعوم على Windows فقط.")
        import ctypes
        virtual_keys = {"previous": 0xB1, "play_pause": 0xB3, "play": 0xB3, "pause": 0xB3, "next": 0xB0}
        if action not in virtual_keys:
            raise ValueError("Unknown media action")
        # The foreground window is usually Tsuki itself when a Dynamic Island button is
        # clicked. Global media virtual keys are delivered to the registered Windows media
        # session instead of posting APPCOMMAND back to Tsuki's own translucent window.
        vk = virtual_keys[action]
        user32 = ctypes.windll.user32
        user32.keybd_event(vk, 0, 0, 0)
        user32.keybd_event(vk, 0, 2, 0)

    def __init__(self):
        self.apps = {
            # More-specific site aliases must be considered before their parent brand.
            "youtube music": ("Open YouTube Music", lambda: webbrowser.open("https://music.youtube.com/")),
            "يوتيوب ميوزك": ("Open YouTube Music", lambda: webbrowser.open("https://music.youtube.com/")),
            "يوتيوب ميوزك": ("Open YouTube Music", lambda: webbrowser.open("https://music.youtube.com/")),
            "youtube": ("Open YouTube", lambda: webbrowser.open("https://www.youtube.com")),
            "يوتيوب": ("Open YouTube", lambda: webbrowser.open("https://www.youtube.com")),
            "instagram": ("Open Instagram", lambda: webbrowser.open("https://www.instagram.com/")),
            "انستغرام": ("Open Instagram", lambda: webbrowser.open("https://www.instagram.com/")),
            "انستجرام": ("Open Instagram", lambda: webbrowser.open("https://www.instagram.com/")),
            "انستقرام": ("Open Instagram", lambda: webbrowser.open("https://www.instagram.com/")),
            "انسقرام": ("Open Instagram", lambda: webbrowser.open("https://www.instagram.com/")),
            "instagram.com": ("Open Instagram", lambda: webbrowser.open("https://www.instagram.com/")),
            "gemini": ("Open Gemini", lambda: webbrowser.open("https://gemini.google.com/app")),
            "جيمناي": ("Open Gemini", lambda: webbrowser.open("https://gemini.google.com/app")),
            "جيميني": ("Open Gemini", lambda: webbrowser.open("https://gemini.google.com/app")),
            "جيمناي": ("Open Gemini", lambda: webbrowser.open("https://gemini.google.com/app")),
            "google": ("Open Google", lambda: webbrowser.open("https://www.google.com/")),
            "جوجل": ("Open Google", lambda: webbrowser.open("https://www.google.com/")),
            "قوقل": ("Open Google", lambda: webbrowser.open("https://www.google.com/")),
            "notepad": ("Open Notepad", lambda: subprocess.Popen(["notepad.exe"])),
            "المفكرة": ("Open Notepad", lambda: subprocess.Popen(["notepad.exe"])),
            "calculator": ("Open Calculator", lambda: subprocess.Popen(["calc.exe"])),
            "الحاسبة": ("Open Calculator", lambda: subprocess.Popen(["calc.exe"])),
            "task manager": ("Open Task Manager", lambda: subprocess.Popen(["taskmgr.exe"])),
            "إدارة المهام": ("Open Task Manager", lambda: subprocess.Popen(["taskmgr.exe"])),
            "file explorer": ("Open File Explorer", lambda: subprocess.Popen(["explorer.exe"])),
            "المستكشف": ("Open File Explorer", lambda: subprocess.Popen(["explorer.exe"])),
            "browser": ("Open Browser", lambda: webbrowser.open("https://www.google.com")),
            "المتصفح": ("Open Browser", lambda: webbrowser.open("https://www.google.com")),
            "chrome": ("Open Chrome", lambda: self.launch_named_or_browser("chrome.exe", "https://www.google.com")),
            "كروم": ("Open Chrome", lambda: self.launch_named_or_browser("chrome.exe", "https://www.google.com")),
            "edge": ("Open Microsoft Edge", lambda: self.launch_named_or_browser("msedge.exe", "https://www.microsoft.com/edge")),
            "discord": ("Open Discord", lambda: self.open_uri_or_web("discord://-/channels/@me", "https://discord.com/app")),
            "steam": ("Open Steam", lambda: self.open_uri_or_web("steam://open/main", "https://store.steampowered.com")),
            "spotify": ("Open Spotify", lambda: self.open_uri_or_web("spotify:", "https://open.spotify.com")),
            "downloads": ("Open Downloads", lambda: subprocess.Popen(["explorer.exe", str(Path.home() / "Downloads")])),
            "التنزيلات": ("Open Downloads", lambda: subprocess.Popen(["explorer.exe", str(Path.home() / "Downloads")])),
            "desktop": ("Open Desktop", lambda: subprocess.Popen(["explorer.exe", str(Path.home() / "Desktop")])),
            "سطح المكتب": ("Open Desktop", lambda: subprocess.Popen(["explorer.exe", str(Path.home() / "Desktop")])),
            "this pc": ("Open This PC", lambda: subprocess.Popen(["explorer.exe", "shell:MyComputerFolder"])),
            "my computer": ("Open This PC", lambda: subprocess.Popen(["explorer.exe", "shell:MyComputerFolder"])),
            "جهاز الكمبيوتر": ("Open This PC", lambda: subprocess.Popen(["explorer.exe", "shell:MyComputerFolder"])),
            "recycle bin": ("Open Recycle Bin", lambda: subprocess.Popen(["explorer.exe", "shell:RecycleBinFolder"])),
            "سلة المحذوفات": ("Open Recycle Bin", lambda: subprocess.Popen(["explorer.exe", "shell:RecycleBinFolder"])),
            "documents": ("فتح المستندات", lambda: subprocess.Popen(["explorer.exe", str(Path.home() / "Documents")])),
            "المستندات": ("فتح المستندات", lambda: subprocess.Popen(["explorer.exe", str(Path.home() / "Documents")])),
            "pictures": ("Open Pictures", lambda: subprocess.Popen(["explorer.exe", str(Path.home() / "Pictures")])),
            "الصور": ("Open Pictures", lambda: subprocess.Popen(["explorer.exe", str(Path.home() / "Pictures")])),
            "epic games": ("Open Epic Games Launcher", self.open_epic_games_launcher),
            "epic games launcher": ("Open Epic Games Launcher", self.open_epic_games_launcher),
            "fortnite": ("Open Fortnite", self.open_fortnite),
            "chatgpt": ("Open ChatGPT", lambda: webbrowser.open("https://chatgpt.com/")),
            "claude": ("Open Claude", lambda: webbrowser.open("https://claude.ai/")),
            "copilot": ("Open Copilot", lambda: webbrowser.open("https://copilot.microsoft.com/")),
            "reddit": ("Open Reddit", lambda: webbrowser.open("https://www.reddit.com/")),
            "twitch": ("Open Twitch", lambda: webbrowser.open("https://www.twitch.tv/")),
            "tiktok": ("Open TikTok", lambda: webbrowser.open("https://www.tiktok.com/")),
            "netflix": ("Open Netflix", lambda: webbrowser.open("https://www.netflix.com/")),
            "whatsapp": ("Open WhatsApp", lambda: webbrowser.open("https://web.whatsapp.com/")),
            "gmail": ("Open Gmail", lambda: webbrowser.open("https://mail.google.com/")),
            "github": ("Open GitHub", lambda: webbrowser.open("https://github.com/")),
            "roblox": ("Open Roblox", self.open_roblox),
            "roblox player": ("Open Roblox", self.open_roblox),
            "روبلوكس": ("Open Roblox", self.open_roblox),
            "valorant": ("Open VALORANT", lambda: self.open_named_app_or_shortcut("valorant")),
            "minecraft": ("Open Minecraft", lambda: self.open_named_app_or_shortcut("minecraft")),
        }
        self.settings = {
            "wifi": "ms-settings:network-wifi",
            "wi-fi": "ms-settings:network-wifi",
            "bluetooth": "ms-settings:bluetooth",
            "الصوت": "ms-settings:sound",
            "sound": "ms-settings:sound",
            "الصوتيات": "ms-settings:sound",
            "display": "ms-settings:display",
            "الشاشة": "ms-settings:display",
            "wallpaper": "ms-settings:personalization-background",
            "الخلفية": "ms-settings:personalization-background",
            "settings": "ms-settings:",
            "الإعدادات": "ms-settings:",
            "network": "ms-settings:network-status",
            "الشبكة": "ms-settings:network-status",
        }

    @staticmethod
    def normalize_command_text(text: str) -> str:
        """Normalize Arabic ASR spellings and common brand transliterations."""
        value = unicodedata.normalize("NFKC", str(text or "")).casefold()
        value = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", value)
        value = value.translate(str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ؤ": "و", "ئ": "ي"}))
        # Speech recognition often writes brand names phonetically in Arabic script.
        aliases = [
            (r"(?:ايبك|ايبيك|ابيك|ابك)\s+(?:قيمز|قميز|جيمز|جيمس|قيمس)", "epic games"),
            (r"ايبك\s+قيمز\s+لانشر", "epic games launcher"),
            (r"فورت\s*نايت|فورتنايت|فوتنايت", "fortnite"),
            (r"فالورانت|فالورنت", "valorant"),
            (r"ماين\s*كرافت|ماينكرافت", "minecraft"),
            (r"روبلوكس", "roblox"),
            (r"ستيم", "steam"),
            (r"ديسكورد", "discord"),
            (r"كروم", "chrome"),
            (r"فايرفوكس", "firefox"),
            # Arabic definite article and common spoken spellings must map to the same website alias.
            (r"(?:ال)?(?:يوتيوب|يوتوب)\s*(?:ميوزك|ميوزيك|music)", "youtube music"),
            (r"(?:ال)?(?:يوتيوب|يوتوب)", "youtube"),
            (r"(?:ال)?(?:انستقرام|انستغرام|انستجرام|انسقرام)", "instagram"),
            (r"(?:ال)?(?:جيمناي|جيميني|جمنائي|جيميناي)", "gemini"),
            (r"(?:ال)?واتساب|واتس\s*اب", "whatsapp"),
            (r"تشات\s*جي\s*بي\s*تي|شات\s*جي\s*بي\s*تي", "chatgpt"),
            (r"كوبايلوت", "copilot"),
            (r"ايج\s*بي\s*ك" , "epic"),
        ]
        for pattern, replacement in aliases:
            value = re.sub(pattern, replacement, value)
        value = re.sub(r"[^a-z0-9\u0600-\u06ff\s._:/,;-]", " ", value)
        value = re.sub(r"\s+", " ", value).strip()
        return value

    @classmethod
    def _extract_launch_target(cls, text: str) -> str | None:
        """Return the app/site target for clear launch commands in English or Levantine Arabic."""
        value = cls.normalize_command_text(text)
        prefixes = (
            "i want you to open", "i would like to open", "i'd like to open", "i want to open",
            "could you launch", "can you launch", "could you open", "can you open", "would you open",
            "could you get me", "can you get me", "open for me", "open me", "please open", "please launch",
            "bring me", "bring up", "take me to", "go into", "go to", "switch to", "get me", "launch", "start", "open up", "open", "run", "play",
            "بدي اياك تفتح", "بدي تفتحلي", "بدي تفتح", "بدي يفتحلي", "بدي يفتح", "بدي افتح", "بدي اشغل", "بدي شغل", "بدي اروح على", "بدي فوت على", "بدي فوت ع",
            "ممكن افتحلي", "ممكن افتح", "ممكن تفتحلي", "ممكن تفتح", "بتقدر تفتح", "بقدر تفتح", "خليني ادخل على", "ممكن تفوتني على",
            "افتح لي", "افتحلي", "افتحي", "افتحوا", "افتح", "فتحلي", "فتحي", "فتح لي",
            "شغل لي", "شغللي", "شغليلي", "شغلي", "شغل", "فوت على", "فوت ع", "فوتلي", "فوت لي", "فوت",
            "ادخل على", "ادخل", "دخلني على", "دخلني", "روح على", "روح", "جيبلي", "هاتلي",
        )
        for prefix in sorted(prefixes, key=len, reverse=True):
            if value == prefix:
                return ""
            if value.startswith(prefix + " "):
                target = value[len(prefix):].strip()
                target = re.sub(r"^(?:على|ع|لي|the|my|an|a|app|application|program|website|site|موقع|الموقع|لعبة|تطبيق|برنامج)\s+", "", target)
                # A conversational suffix such as “on Google” names the preferred browser/search
                # context, not a second app target. The default browser still opens the requested site.
                target = cls._strip_browser_context(target)
                return target.strip(" .,:;-_")
        return None

    @staticmethod
    def _strip_browser_context(value: str) -> str:
        """Remove a spoken browser suffix without changing the requested destination."""
        value = (value or "").strip()
        patterns = (
            r"\s+(?:على|علي|ع|ب|في|داخل)\s+(?:google|جوجل|قوقل|المتصفح|كروم|جوجل كروم|مايكروسوفت ايدج)\s*$",
            r"\s+(?:on|in|using|with)\s+(?:google|google chrome|chrome|the browser|my browser|edge|microsoft edge)\s*$",
            r"\s+(?:بالمتصفح|على المتصفح|في المتصفح|من خلال المتصفح)\s*$",
        )
        for pattern in patterns:
            value = re.sub(pattern, "", value, flags=re.IGNORECASE).strip()
        return value

    def _extract_direct_app_target(self, text: str) -> str | None:
        """Handle ASR that drops the verb, but only when the remaining text is an exact known app alias."""
        normalized = self._strip_browser_context(self.normalize_command_text(text))
        normalized = re.sub(r"\s+(?:please|من فضلك|لو سمحت|بليز)$", "", normalized, flags=re.IGNORECASE).strip()
        # Exact match only: ordinary questions about an app should remain chat, not launch it.
        for key in sorted(self.apps.keys(), key=lambda item: len(self.normalize_command_text(item)), reverse=True):
            alias = self.normalize_command_text(key)
            if alias and normalized == alias:
                return alias
        return None

    @classmethod
    def _split_launch_targets(cls, target: str) -> list[str]:
        """Split simple multi-app requests without sending each item through the LLM."""
        parts = re.split(r"\s*(?:,|;|\band\b|\bthen\b|\balso\b|\bوبعدها\b|\bثم\b|\bكمان\b|\s+و\s+)\s*", target, flags=re.IGNORECASE)
        cleaned = []
        for part in parts:
            part = re.sub(r"^(?:على|ع|لي|the|my|app|application|program|لعبة|تطبيق|برنامج)\s+", "", part.strip())
            if part and part not in cleaned:
                cleaned.append(part)
        return cleaned or ([target.strip()] if target.strip() else [])

    @staticmethod
    def _get_shortcut_files():
        """Cache Start-menu and desktop shortcuts, plus URL shortcuts, for generic installed-app lookup."""
        if os.name != "nt":
            return []
        now = time.monotonic()
        cached = WindowsActions._start_menu_shortcuts_cache
        if cached is not None and now - WindowsActions._start_menu_cache_at <= 60:
            return cached
        roots = [
            Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
            Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "Microsoft/Windows/Start Menu/Programs",
            Path.home() / "Desktop",
            Path(os.environ.get("PUBLIC", r"C:\Users\Public")) / "Desktop",
        ]
        found = []
        extensions = ("*.lnk", "*.url", "*.appref-ms")
        for root in roots:
            if not root.is_dir():
                continue
            for pattern in extensions:
                try:
                    for item in root.rglob(pattern):
                        found.append(item)
                        if len(found) >= 7000:
                            break
                except (OSError, PermissionError):
                    continue
                if len(found) >= 7000:
                    break
            if len(found) >= 7000:
                break
        WindowsActions._start_menu_shortcuts_cache = found
        WindowsActions._start_menu_cache_at = now
        return found

    @classmethod
    def _get_start_apps(cls):
        """Read Windows' own Start-app catalog so packaged/MSIX apps are discoverable too.

        The PowerShell command is fixed and read-only; user text is never embedded in a command.
        Results are cached briefly to avoid scanning Windows on every request.
        """
        if os.name != "nt":
            return []
        now = time.monotonic()
        cached = cls._start_apps_cache
        if cached is not None and now - cls._start_apps_cache_at <= 60:
            return cached
        command = "Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress"
        try:
            result = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=8,
                check=False,
                **({"creationflags": subprocess.CREATE_NO_WINDOW} if hasattr(subprocess, "CREATE_NO_WINDOW") else {}),
            )
            raw = (result.stdout or "").strip()
            data = json.loads(raw) if raw else []
            if isinstance(data, dict):
                data = [data]
            apps = [item for item in data if isinstance(item, dict) and item.get("Name") and item.get("AppID")]
        except Exception:
            apps = []
        cls._start_apps_cache = apps
        cls._start_apps_cache_at = now
        return apps

    @classmethod
    def _find_start_apps_app(cls, request_text: str):
        """Match a request to a Windows Start app, including packaged apps with no .lnk file."""
        if os.name != "nt":
            return None
        query = cls.normalize_command_text(request_text)
        if len(query) < 2:
            return None
        best_score, second_score, best_match = 0.0, 0.0, None
        for item in cls._get_start_apps():
            app_name = str(item.get("Name", "")).strip()
            app_id = str(item.get("AppID", "")).strip()
            if not app_name or not app_id:
                continue
            normalized_name = cls.normalize_command_text(app_name)
            if not normalized_name:
                continue
            if query == normalized_name:
                score = 1.0
            elif len(query) >= 3 and (query in normalized_name or normalized_name in query):
                score = 0.95
            else:
                seq = SequenceMatcher(None, query, normalized_name).ratio()
                q_tokens, n_tokens = set(query.split()), set(normalized_name.split())
                overlap = len(q_tokens & n_tokens) / max(1, len(q_tokens | n_tokens))
                score = max(seq, 0.50 * seq + 0.50 * overlap)
            if score > best_score:
                second_score = best_score
                best_score = score
                best_match = (f"shell:AppsFolder\\{app_id}", app_name)
            elif score > second_score:
                second_score = score
        # Short names are ambiguous, so require stronger matches. Fuzzy matching is conservative
        # to avoid accidentally starting a different program with a similar name.
        threshold = 0.86 if len(query) <= 4 else (0.74 if len(query) >= 10 else 0.78)
        if best_match and best_score >= threshold:
            if best_score < 0.95 and second_score and best_score - second_score < 0.045:
                return None
            return best_match
        return None

    @staticmethod
    def _launch_found_item(path_or_uri):
        """Launch a discovered shortcut or Windows AppsFolder entry without a shell command."""
        value = str(path_or_uri)
        if os.name == "nt":
            if value.casefold().startswith("shell:appsfolder\\"):
                subprocess.Popen(["explorer.exe", value])
            else:
                os.startfile(value)
        else:
            subprocess.Popen([value])

    @classmethod
    def _find_start_menu_shortcut(cls, request_text: str):
        """Find a close local app shortcut, tolerating phonetic Arabic app names."""
        if os.name != "nt":
            return None
        normalized = cls.normalize_command_text(request_text)
        stop = {
            "open", "launch", "start", "run", "please", "the", "my", "app", "application", "program", "game",
            "افتح", "افتحلي", "شغل", "شغللي", "شغلي", "فوت", "على", "ع", "لي", "ممكن", "ادخل", "روح", "و", "ثم", "كمان", "من", "فضلك", "لعبة", "تطبيق", "برنامج"
        }
        tokens = [part for part in normalized.split() if part not in stop]
        if not tokens:
            return None
        candidates = []
        for size in (1, 2, 3, 4, 5):
            for index in range(max(0, len(tokens) - size + 1)):
                candidates.append(" ".join(tokens[index:index + size]))
        candidates = list(dict.fromkeys(candidates))
        best = (0.0, None, "")
        threshold = 0.74 if len(max(candidates, key=len, default="")) >= 7 else 0.82
        for shortcut in cls._get_shortcut_files():
            name = cls.normalize_command_text(shortcut.stem)
            if not name:
                continue
            score = max((SequenceMatcher(None, name, candidate).ratio() for candidate in candidates), default=0.0)
            if any(candidate and (candidate == name or candidate in name or name in candidate) for candidate in candidates):
                score = max(score, 0.93)
            # Short query names are especially ambiguous; prefer exact/sub-string matches for them.
            if score > best[0]:
                best = (score, shortcut, shortcut.stem)
        return (best[1], best[2]) if best[1] is not None and best[0] >= threshold else None

    @classmethod
    def _find_registered_app(cls, request_text: str):
        """Fallback search in Windows uninstall registry display names; launches only an existing EXE icon path."""
        if os.name != "nt":
            return None
        try:
            import winreg
        except ImportError:
            return None
        query = cls.normalize_command_text(request_text)
        if len(query) < 3:
            return None
        roots = [
            (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall", 0),
            (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Uninstall", winreg.KEY_WOW64_64KEY),
            (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Uninstall", winreg.KEY_WOW64_32KEY),
        ]
        best = (0.0, None, "")
        for hive, path, view in roots:
            try:
                with winreg.OpenKey(hive, path, 0, winreg.KEY_READ | view) as parent:
                    count = winreg.QueryInfoKey(parent)[0]
                    for i in range(count):
                        try:
                            subname = winreg.EnumKey(parent, i)
                            with winreg.OpenKey(parent, subname) as sub:
                                display_name = str(winreg.QueryValueEx(sub, "DisplayName")[0])
                                try:
                                    icon = str(winreg.QueryValueEx(sub, "DisplayIcon")[0])
                                except OSError:
                                    continue
                        except OSError:
                            continue
                        norm_name = cls.normalize_command_text(display_name)
                        score = 1.0 if query == norm_name or query in norm_name else SequenceMatcher(None, query, norm_name).ratio()
                        if score < 0.78 or score <= best[0]:
                            continue
                        match = re.match(r'^\s*"?(.+?\.exe)"?(?:\s*,\s*-?\d+)?\s*$', os.path.expandvars(icon), re.IGNORECASE)
                        if not match:
                            continue
                        exe = Path(match.group(1).strip().strip('"'))
                        if exe.is_file() and exe.suffix.lower() == ".exe":
                            best = (score, exe, display_name)
            except OSError:
                continue
        return (best[1], best[2]) if best[1] is not None else None

    @staticmethod
    def open_epic_games_launcher():
        """Open the Epic Games Launcher using its actual executable or registered shortcut."""
        if os.name != "nt":
            webbrowser.open("https://store.epicgames.com/")
            return
        roots = [os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), os.environ.get("ProgramFiles", r"C:\Program Files")]
        for root in roots:
            exe = Path(root) / "Epic Games" / "Launcher" / "Portal" / "Binaries" / "Win64" / "EpicGamesLauncher.exe"
            if exe.is_file():
                subprocess.Popen([str(exe)])
                return
        match = WindowsActions._find_start_menu_shortcut("epic games launcher") or WindowsActions._find_start_menu_shortcut("epic games")
        if match:
            os.startfile(str(match[0]))
            return
        # Fall back to a documented URI so Windows can open the registered Epic launcher if present.
        try:
            os.startfile("com.epicgames.launcher://apps")
            return
        except OSError as exc:
            raise FileNotFoundError("لم أجد اختصار Epic Games Launcher أو ملفه التنفيذي. افتحه مرة من Start Menu أو ثبّته أولًا.") from exc

    @staticmethod
    def open_fortnite():
        if os.name == "nt":
            os.startfile("com.epicgames.launcher://apps/Fortnite?action=launch&silent=true")
        else:
            webbrowser.open("https://store.epicgames.com/p/fortnite")

    def open_roblox(self):
        """Launch the installed Roblox app, not a Google search or website, when requested as an app."""
        if os.name != "nt":
            raise FileNotFoundError("Roblox desktop launching is supported on Windows. Install the app first.")

        # Prefer the Start Apps catalog: this is how packaged and Microsoft Store apps
        # are represented in modern Windows and is more reliable than guessing EXE paths.
        match = (self._find_start_apps_app("Roblox")
                 or self._find_start_menu_shortcut("Roblox")
                 or self._find_registered_app("Roblox"))
        if match:
            self._launch_found_item(match[0])
            return

        # Classic Roblox installs keep versioned launchers below LocalAppData. Only launch
        # an existing executable from that known vendor directory; never form a shell command.
        local = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
        versions = local / "Roblox" / "Versions"
        if versions.is_dir():
            candidates = []
            try:
                for folder in versions.glob("version-*"):
                    for filename in ("RobloxPlayerLauncher.exe", "RobloxPlayerBeta.exe"):
                        executable = folder / filename
                        if executable.is_file():
                            candidates.append(executable)
            except OSError:
                candidates = []
            if candidates:
                candidate = sorted(candidates, key=lambda path: path.stat().st_mtime, reverse=True)[0]
                subprocess.Popen([str(candidate)], cwd=str(candidate.parent))
                return

        raise FileNotFoundError(
            "Roblox does not appear in the installed Windows apps or Start menu. "
            "Install Roblox or open it once from Windows Start, then try again. "
            "I did not replace your app request with a Google search."
        )

    def open_named_app_or_shortcut(self, query: str):
        match = self._find_start_menu_shortcut(query) or self._find_start_apps_app(query) or self._find_registered_app(query)
        if not match:
            raise FileNotFoundError(f"لم أجد اختصارًا أو تطبيقًا مثبتًا باسم قريب من: {query}")
        path, name = match
        self._launch_found_item(path)

    @staticmethod
    def launch_named_or_browser(executable: str, fallback_url: str):
        try:
            subprocess.Popen([executable])
        except Exception:
            webbrowser.open(fallback_url)

    @staticmethod
    def open_uri_or_web(uri: str, fallback_url: str):
        try:
            if os.name == "nt":
                os.startfile(uri)
            else:
                webbrowser.open(fallback_url)
        except Exception:
            webbrowser.open(fallback_url)

    def run_phrase(self, text: str) -> tuple[bool, str]:
        raw = (text or "").strip()
        if not raw:
            return False, ""
        original = raw.casefold()
        normalized = self.normalize_command_text(raw)

        # Route common media commands locally before the model is asked to answer.
        # Windows media keys target the active registered media session; they do not
        # pretend to choose a particular song or click inside a website.
        media_intents = (
            ("previous", ("previous song", "previous track", "الاغنية السابقة", "الاغنيه السابقه", "المقطع السابق", "السابق")),
            ("next", ("next song", "next track", "الاغنية التالية", "الاغنيه التاليه", "الاغنية الجاية", "الاغنيه الجايه", "المقطع التالي", "التالي")),
            ("pause", ("pause music", "pause the music", "وقف الموسيقى", "وقف الموسيقي", "اوقف الموسيقى", "اوقف الموسيقي", "وقف الاغنية", "اوقف الاغنية", "ايقاف الموسيقى", "ايقاف الموسيقي", "ايقاف الاغنية")),
            ("play", ("resume music", "resume playback", "كمل الموسيقى", "كمل الاغنية", "شغل الموسيقى", "شغل الموسيقي", "شغل الاغنية", "شغل الأغنية", "تشغيل الموسيقى", "تشغيل الموسيقي", "تشغيل الاغنية", "play music", "resume music", "play song")),
            ("play_pause", ("play pause", "toggle playback", "بدل تشغيل الموسيقى", "شغل او وقف الموسيقى")),
        )
        for action, phrases in media_intents:
            if any(phrase in normalized for phrase in phrases):
                try:
                    self.media_action(action)
                    labels = {
                        "previous": ("Moved to the previous track in the active media player.", "انتقلت للأغنية السابقة في مشغل الوسائط النشط."),
                        "next": ("Skipped to the next track in the active media player.", "انتقلت للأغنية التالية في مشغل الوسائط النشط."),
                        "pause": ("Sent a pause command to the active media player.", "أرسلت أمر إيقاف مؤقت لمشغل الوسائط النشط."),
                        "play": ("Sent a play command to the active media player.", "أرسلت أمر تشغيل لمشغل الوسائط النشط."),
                        "play_pause": ("Toggled playback in the active media player.", "بدّلت حالة التشغيل في مشغل الوسائط النشط."),
                    }
                    is_ar = bool(re.search(r"[\u0600-\u06ff]", raw))
                    return True, labels[action][1 if is_ar else 0]
                except Exception as exc:
                    return True, f"تعذر التحكم بمشغل الوسائط: {exc}" if re.search(r"[\u0600-\u06ff]", raw) else f"Media control failed: {exc}"

        # A named song is a search request, not proof that playback started.
        named_song = re.match(r"^(?:شغل|شغلي|شغللي|play)\s+(?:لي\s+)?(?:اغنية|الأغنية|الاغنية|song|track)\s+(.+)$", raw, re.IGNORECASE)
        if named_song:
            song = named_song.group(1).strip(" \"'؟?!.")
            if song:
                try:
                    url = "https://music.youtube.com/search?q=" + quote_plus(song)
                    opened = webbrowser.open(url)
                    if opened is False:
                        raise RuntimeError("The browser did not confirm opening the search page.")
                    return True, (f"فتحت نتائج البحث عن {song} في YouTube Music. اختار النتيجة لتشغيلها؛ ما رح أدّعي إنها اشتغلت قبل التأكد." if re.search(r"[\u0600-\u06ff]", raw) else f"Opened YouTube Music search results for {song}. Choose a result to start playback; I won't claim it is playing until confirmed.")
                except Exception as exc:
                    return True, f"تعذر فتح نتائج الأغنية: {exc}" if re.search(r"[\u0600-\u06ff]", raw) else f"Could not open song search: {exc}"
        sensitive_tokens = (
            "احذف", "delete", "shutdown", "اطفئ الجهاز", "اطفي الجهاز", "اقفل الجهاز",
            "ايقاف تشغيل الكمبيوتر", "restart computer", "اعد تشغيل الكمبيوتر", "اعد التشغيل",
            "format drive", "هيي القرص", "فرمت القرص", "wipe drive", "delete all files",
        )
        if any(token in original or token in normalized for token in sensitive_tokens):
            return True, "هذا إجراء حساس؛ لن أنفّذ أوامر حذف أو طاقة مباشرة من المحادثة. استخدم صفحة Power أو مدير الملفات للتأكيد أولًا."

        target = self._extract_launch_target(raw)
        if target is None:
            # Speech recognizers occasionally omit the verb. Accept only an exact known app alias here.
            target = self._extract_direct_app_target(raw)
        if target is not None:
            target_norm = self.normalize_command_text(target)
            if not target_norm:
                return True, "احكيلي اسم التطبيق اللي بدك أفتحه."

            successes: list[str] = []
            failures: list[str] = []
            launched_labels: set[str] = set()
            # First run every known app alias found in the full request (handles multi-app requests).
            for key, action in sorted(self.apps.items(), key=lambda item: len(item[0]), reverse=True):
                if not (isinstance(action, tuple) and len(action) == 2 and callable(action[1])):
                    continue
                key_norm = self.normalize_command_text(key)
                if not key_norm or not re.search(r"(?<![a-z0-9\u0600-\u06ff])" + re.escape(key_norm) + r"(?![a-z0-9\u0600-\u06ff])", target_norm):
                    continue
                # Don't launch a shorter alias when it is contained in a more specific alias.
                if key_norm == "youtube" and re.search(r"(?<![a-z0-9])youtube\s+music(?![a-z0-9])", target_norm):
                    continue
                label, fn = action
                if label in launched_labels:
                    continue
                launched_labels.add(label)
                try:
                    fn()
                    successes.append(label.removeprefix("فتح ").removeprefix("Open "))
                except Exception as e:
                    failures.append(f"{label.removeprefix('فتح ').removeprefix('Open ')}: {e}")

            # Search each remaining target against local shortcuts/registered apps, not just a fixed list.
            targets = self._split_launch_targets(target_norm)
            for part in targets:
                if not part:
                    continue
                direct_known = any(
                    self.normalize_command_text(key) == part
                    for key in self.apps.keys()
                    if len(self.normalize_command_text(key)) >= 3
                )
                if direct_known:
                    continue
                settings_match = next(((key, uri) for key, uri in self.settings.items()
                                       if self.normalize_command_text(key) in part and len(self.normalize_command_text(key)) >= 3), None)
                if settings_match:
                    key, uri = settings_match
                    try:
                        if os.name == "nt":
                            os.startfile(uri)
                        else:
                            webbrowser.open("https://support.microsoft.com/windows")
                        successes.append("Windows Settings: " + key)
                    except Exception as e:
                        failures.append(f"{key}: {e}")
                    continue
                # Fuzzy-match short speech-to-text misspellings against the app names and aliases.
                # This covers common recognitions such as "instgram" for Instagram.
                fuzzy = (0.0, None, None)
                for app_key, action in self.apps.items():
                    if not (isinstance(action, tuple) and len(action) == 2 and callable(action[1])):
                        continue
                    label, fn = action
                    if label in launched_labels:
                        continue
                    alias = self.normalize_command_text(app_key)
                    if len(alias) < 4:
                        continue
                    score = SequenceMatcher(None, alias, part).ratio()
                    # Prefer exact aliases; the threshold reduces accidentally launching a similarly named app.
                    threshold = 0.78 if len(alias) >= 6 else 0.86
                    if score >= threshold and score > fuzzy[0]:
                        fuzzy = (score, label, fn)
                if fuzzy[1] is not None:
                    label, fn = fuzzy[1], fuzzy[2]
                    launched_labels.add(label)
                    try:
                        fn()
                        successes.append(label.removeprefix("فتح ").removeprefix("Open "))
                    except Exception as e:
                        failures.append(f"{label.removeprefix('فتح ').removeprefix('Open ')}: {e}")
                    continue
                match = self._find_start_menu_shortcut(part) or self._find_start_apps_app(part) or self._find_registered_app(part)
                if match:
                    path, app_name = match
                    if app_name.casefold() in {item.casefold() for item in successes} or app_name in launched_labels:
                        continue
                    try:
                        self._launch_found_item(path)
                        successes.append(app_name)
                    except Exception as e:
                        failures.append(f"{app_name}: {e}")
                else:
                    # Explicit URL/domain is safe to open in the user's default browser.
                    if re.match(r"^(?:https?://|www\.)", part, re.IGNORECASE):
                        try:
                            webbrowser.open(part if part.startswith(("http://", "https://")) else "https://" + part)
                            successes.append(part)
                        except Exception as e:
                            failures.append(f"{part}: {e}")
                    elif " " not in part and "." in part and len(part) > 4:
                        try:
                            webbrowser.open("https://" + part)
                            successes.append(part)
                        except Exception as e:
                            failures.append(f"{part}: {e}")
                    else:
                        # An explicit "open X" is treated as an app-launch request, not as
                        # permission to replace the intent with a Google search. Search the web
                        # only for a URL/domain or when the user explicitly asked to search.
                        failures.append(f"{part} (not found among installed apps or shortcuts)")

            # Keep Fortnite deep-link semantics; Epic's launcher handles auth and install status.
            if "fortnite" in target_norm and "Fortnite" not in successes:
                try:
                    self.open_fortnite()
                    successes.append("Fortnite")
                except Exception as e:
                    failures.append(f"Fortnite: {e}")

            is_english = bool(re.search(r"[a-z]", normalized)) and not bool(re.search(r"[\u0600-\u06ff]", original))
            if successes:
                prefix = "Opened " if is_english else "فتحت "
                result = prefix + ", ".join(dict.fromkeys(successes)) + "."
                if failures:
                    result += (" Could not find/open: " if is_english else " ما لقيت/ما قدرت أفتح: ") + ", ".join(dict.fromkeys(failures)) + "."
                return True, result
            missing = ", ".join(dict.fromkeys(failures)) or target_norm
            if is_english:
                return True, f"I couldn't find an installed app or Start-menu shortcut matching '{missing}'. Try its exact name, or add its EXE/LNK under Apps & Shortcuts."
            return True, f"ما لقيت تطبيقًا أو اختصارًا قريبًا من «{missing}». جرّب اسمه الأدق أو أضف ملفه من Apps & Shortcuts."

        # Common power/audio requests remain brokered explicitly; no model-generated shell commands run.
        volume_up = any(p in normalized for p in ("ارفع الصوت", "علي الصوت", "زود الصوت", "increase volume", "turn up the volume"))
        volume_down = any(p in normalized for p in ("خفض الصوت", "وطي الصوت", "قلل الصوت", "decrease volume", "turn down the volume"))
        mute = any(p in normalized for p in ("اكتم الصوت", "كتم الصوت", "mute volume", "mute audio"))
        if volume_up or volume_down or mute:
            current = self.get_volume()
            target_volume = 0 if mute else min(100, (current if current is not None else 50) + 10) if volume_up else max(0, (current if current is not None else 50) - 10)
            if self.set_volume(target_volume):
                return True, f"تم ضبط مستوى الصوت إلى {target_volume}%."
            try:
                self.open_settings("ms-settings:sound")
                return True, "لم أتمكن من ضبط الصوت مباشرة؛ فتحت إعدادات Windows للصوت."
            except Exception as e:
                return True, f"تعذر ضبط الصوت: {e}"
        if normalized in ("اعرض احصائيات جهازي", "show system stats", "افتح الاحصائيات", "system stats"):
            return True, "افتح صفحة Stats لعرض بيانات النظام الحقيقية."
        return False, ""

    @staticmethod
    def open_settings(uri: str):
        if os.name == "nt":
            os.startfile(uri)
        else:
            raise RuntimeError("هذه الوظيفة مدعومة على Windows فقط.")

    @staticmethod
    def set_wallpaper(path: str):
        if os.name != "nt":
            raise RuntimeError("تغيير الخلفية مدعوم على Windows فقط.")
        import ctypes
        p = str(Path(path).resolve())
        if not Path(p).is_file():
            raise FileNotFoundError(p)
        ok = ctypes.windll.user32.SystemParametersInfoW(20, 0, p, 3)
        if not ok:
            raise OSError("لم يتمكن Windows من تغيير الخلفية.")

    @staticmethod
    def power_action(action: str):
        if os.name != "nt":
            raise RuntimeError("هذه الوظيفة مدعومة على Windows فقط.")
        if action == "lock":
            ctypes = __import__("ctypes")
            ctypes.windll.user32.LockWorkStation()
        elif action == "sleep":
            # Windows powercfg sleep command; caller must confirm first.
            subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
        elif action == "shutdown":
            subprocess.Popen(["shutdown.exe", "/s", "/t", "0"])
        elif action == "restart":
            subprocess.Popen(["shutdown.exe", "/r", "/t", "0"])
        else:
            raise ValueError("إجراء طاقة غير معروف")

    @staticmethod
    def get_volume() -> int | None:
        if os.name != "nt":
            return None
        try:
            from pycaw.pycaw import AudioUtilities
            volume = AudioUtilities.GetSpeakers().EndpointVolume
            return round(volume.GetMasterVolumeLevelScalar() * 100)
        except Exception:
            return None

    @staticmethod
    def set_volume(percent: int) -> bool:
        if os.name != "nt":
            return False
        try:
            from pycaw.pycaw import AudioUtilities
            speaker = AudioUtilities.GetSpeakers()
            volume = speaker.EndpointVolume
            volume.SetMasterVolumeLevelScalar(max(0, min(100, percent)) / 100.0, None)
            return True
        except Exception:
            return False


def read_system_stats() -> dict:
    vm = psutil.virtual_memory()
    disk_root = os.environ.get("SystemDrive", "C:") + "\\" if os.name == "nt" else "/"
    try:
        disk = psutil.disk_usage(disk_root)
    except Exception:
        disk = psutil.disk_usage(str(Path.home()))
    net = psutil.net_io_counters()
    stats = {
        "cpu_percent": psutil.cpu_percent(interval=None),
        "ram_percent": vm.percent,
        "ram_used_gb": vm.used / (1024 ** 3),
        "ram_total_gb": vm.total / (1024 ** 3),
        "disk_percent": disk.percent,
        "disk_used_gb": disk.used / (1024 ** 3),
        "disk_total_gb": disk.total / (1024 ** 3),
        "net_sent": net.bytes_sent,
        "net_recv": net.bytes_recv,
        "gpu_percent": None,
        "gpu_temp": None,
        "gpu_name": "غير متاح",
        "uptime_seconds": max(0, int(time.time() - psutil.boot_time())),
        "top_processes": [],
    }
    try:
        processes = []
        for process in psutil.process_iter(["name", "memory_info"]):
            try:
                info = process.info
                memory = getattr(info.get("memory_info"), "rss", 0) or 0
                if info.get("name") and memory > 0:
                    processes.append({"name": str(info["name"]), "ram_mb": memory / (1024 ** 2)})
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        stats["top_processes"] = sorted(processes, key=lambda item: item["ram_mb"], reverse=True)[:8]
    except Exception:
        pass
    try:
        nvidia_smi = shutil.which("nvidia-smi")
        if not nvidia_smi and os.name == "nt":
            candidate = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "NVIDIA Corporation" / "NVSMI" / "nvidia-smi.exe"
            if candidate.exists(): nvidia_smi = str(candidate)
        if nvidia_smi:
            run_kwargs = {
                "capture_output": True,
                "text": True,
                "timeout": 2,
                "check": True,
            }
            # Do not flash a console window on every periodic GPU statistics refresh.
            if os.name == "nt":
                run_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            out = subprocess.run(
                [nvidia_smi, "--query-gpu=name,utilization.gpu,temperature.gpu", "--format=csv,noheader,nounits"],
                **run_kwargs
            ).stdout.strip().splitlines()[0]
            cols = [x.strip() for x in out.split(",")]
            stats["gpu_name"] = cols[0]
            stats["gpu_percent"] = float(cols[1]) if cols[1] != "[N/A]" else None
            stats["gpu_temp"] = float(cols[2]) if cols[2] != "[N/A]" else None
    except Exception:
        pass
    return stats
