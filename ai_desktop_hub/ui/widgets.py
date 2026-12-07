from __future__ import annotations
import math
import time
from pathlib import Path
from PySide6.QtCore import Qt, QTimer, Signal, QPropertyAnimation, QEasingCurve, QRect, QRectF, QPointF
from PySide6.QtGui import QColor, QPainter, QRadialGradient, QPen, QBrush, QFont, QPixmap, QPainterPath
from PySide6.QtWidgets import QWidget, QFrame, QHBoxLayout, QVBoxLayout, QGridLayout, QLabel, QPushButton, QMenu, QLineEdit, QSizePolicy

PALETTE = {
    # User-selected palette: Black / Dark Coffee / Taupe / Almond Cream / Snow.
    "bg": "#071116", "panel": "#111B22", "panel2": "#17252D", "edge": "#31545B",
    "text": "#F4FBFC", "muted": "#91A5AA", "mint": "#79EEE5", "peach": "#35D7D1",
    "blue": "#70EDE5", "red": "#F08A9B", "purple": "#57C9D7"
}

class CircularGauge(QWidget):
    """Paint-safe circular system meter matching the supplied Stats reference."""
    def __init__(self, label: str = "", parent=None):
        super().__init__(parent)
        self.label = label
        self.value = None
        self.setMinimumSize(94, 94)
        self.setMaximumSize(132, 132)
        self.setSizePolicy(self.sizePolicy().horizontalPolicy(), self.sizePolicy().verticalPolicy())
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def set_value(self, value):
        try:
            self.value = None if value is None else max(0.0, min(100.0, float(value)))
        except (TypeError, ValueError):
            self.value = None
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        side = min(self.width(), self.height())
        margin = max(7.0, side * 0.095)
        rect = QRectF((self.width()-side)/2+margin, (self.height()-side)/2+margin,
                      side-2*margin, side-2*margin)
        thickness = max(5.0, side * 0.075)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#262630"), thickness, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(rect, 90*16, -360*16)
        if self.value is not None:
            label_key = self.label.strip().upper()
            if label_key == "GPU":
                color = QColor("#F3B3C7")
            elif label_key in ("CPU", "RAM"):
                color = QColor("#BDE9B7")
            else:
                color = QColor("#8BF4EC")
            if self.value >= 92:
                color = QColor("#D59AA3")
            p.setPen(QPen(color, thickness, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(rect, 90*16, -int(360*16*self.value/100.0))
        p.setPen(QColor("#F4FBFC"))
        font = QFont("Segoe UI Variable", max(12, int(side*0.16)))
        font.setWeight(QFont.Weight.DemiBold)
        p.setFont(font)
        value_text = "—" if self.value is None else f"{round(self.value)}%"
        p.drawText(QRectF(0, self.height()*0.34, self.width(), self.height()*0.28),
                   Qt.AlignmentFlag.AlignCenter, value_text)
        p.setPen(QColor("#91A5AA"))
        subfont = QFont("Segoe UI Variable", max(7, int(side*0.075)))
        p.setFont(subfont)
        p.drawText(QRectF(0, self.height()*0.61, self.width(), self.height()*0.18),
                   Qt.AlignmentFlag.AlignCenter, self.label.upper())
        p.end()


class OrbFaceWidget(QWidget):
    """Original vector-painted animated orb; no raster artwork required."""
    def __init__(self, parent=None, state="greeting"):
        super().__init__(parent)
        self.state = state
        self.phase = 0.0
        self.blink = False
        self.outfit = "classic"
        self._tap_count = 0
        self._last_tap = 0.0
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumSize(76, 76)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(42)
        self.blink_timer = QTimer(self)
        self.blink_timer.timeout.connect(self._blink_once)
        self.blink_timer.start(3800)

    def set_state(self, state: str):
        self.state = state.lower()
        self.update()

    def set_outfit(self, outfit: str):
        self.outfit = str(outfit or "classic").lower()
        self.update()

    def _tick(self):
        self.phase += 0.055
        self.update()

    def _blink_once(self):
        self.blink = True
        self.update()
        QTimer.singleShot(130, self._end_blink)

    def _end_blink(self):
        self.blink = False
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(self.width(), self.height())
        cx, cy = self.width()/2, self.height()/2
        r = side * 0.40
        bob_scale = 0.085 if self.state == "dancing" else (0.028 if self.state in ("listening", "speaking", "working", "thinking") else 0.018)
        bob = math.sin(self.phase * (2.45 if self.state == "dancing" else 1.0)) * side * bob_scale
        dance_dx = math.sin(self.phase * 2.05) * side * 0.035 if self.state == "dancing" else 0.0
        if self.state == "dancing":
            p.save()
            p.translate(cx, cy + bob)
            p.rotate(math.sin(self.phase * 2.05) * 7.0)
            p.translate(-cx, -cy - bob)
        # Neon cyan / blue bloom, tuned to the Hatsune Miku identity.
        mood = self.state
        glow_color = QColor(112, 226, 248, 78) if mood not in ("error", "annoyed") else QColor(255, 104, 150, 75)
        glow = QRadialGradient(cx, cy + bob, r*1.52)
        glow.setColorAt(0, glow_color)
        glow.setColorAt(0.54, QColor(119, 111, 255, 28))
        glow.setColorAt(1, QColor(55, 63, 92, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(glow))
        p.drawEllipse(cx-r*1.52, cy-r*1.52+bob, 2*r*1.52, 2*r*1.52)
        # A slowly orbiting accent arc gives the orb an active, living feel without video assets.
        p.save(); p.translate(cx, cy + bob); p.rotate(self.phase * 13.0)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(130, 233, 250, 115), max(1.1, side*0.012)))
        p.drawArc(QRectF(-r*1.12, -r*1.12, 2*r*1.12, 2*r*1.12), 18*16, 74*16)
        p.setPen(QPen(QColor(166, 132, 255, 175), max(1.0, side*0.010)))
        p.drawArc(QRectF(-r*1.12, -r*1.12, 2*r*1.12, 2*r*1.12), 205*16, 48*16)
        p.restore()
        # Glossy luminous face gradient, no flat grey sphere.
        face = QRadialGradient(cx-r*.32, cy-r*.40+bob, r*1.85)
        face.setColorAt(0, QColor(226, 255, 255))
        face.setColorAt(0.32, QColor(116, 222, 250))
        face.setColorAt(0.68, QColor(74, 135, 255))
        face.setColorAt(1, QColor(137, 96, 244))
        p.setBrush(QBrush(face))
        p.setPen(QPen(QColor(228, 248, 255, 170), max(1, side*0.010)))
        p.drawEllipse(cx-r, cy-r+bob, 2*r, 2*r)
        # The compact assistant status visor from the supplied references: a dark horizontal faceplate
        # with a luminous white slit rather than cartoon eyes and a mouth.
        state = self.state
        eye_y = cy - r * 0.04 + bob  # retained as the reference line for the Stealth outfit
        visor_w = r * 1.58
        visor_h = r * 0.62
        visor = QRectF(cx - visor_w / 2, cy - visor_h / 2 + bob, visor_w, visor_h)
        p.setPen(QPen(QColor(31, 28, 48, 225), max(1.0, side * 0.012)))
        p.setBrush(QBrush(QColor(4, 5, 13, 248)))
        p.drawRoundedRect(visor, visor_h * 0.48, visor_h * 0.48)
        slit_y = cy + bob
        slit_half = r * (0.28 if state in ("sleeping", "dizzy") else 0.37)
        if state == "working" or state == "thinking":
            # Three breathing dots make the thinking state legible without text.
            dot_r = max(1.6, r * 0.055)
            p.setPen(Qt.PenStyle.NoPen)
            for i in range(3):
                pulse = (math.sin(self.phase * 2.8 + i * 1.7) + 1.0) * 0.5
                p.setBrush(QColor(235, 248, 255, int(115 + pulse * 140)))
                p.drawEllipse(QPointF(cx + (i - 1) * r * 0.20, slit_y), dot_r * (0.65 + 0.45 * pulse), dot_r * (0.65 + 0.45 * pulse))
        else:
            slit_color = QColor(255, 128, 160) if state in ("error", "annoyed") else QColor(250, 254, 255)
            if state == "listening":
                slit_color = QColor(190, 248, 255)
                slit_half *= 0.93
            elif state == "speaking":
                slit_half = r * (0.20 + 0.055 * (0.5 + 0.5 * math.sin(self.phase * 5.0)))
            elif state == "dancing":
                slit_half = r * (0.28 + 0.12 * (0.5 + 0.5 * math.sin(self.phase * 4.0)))
                slit_y += math.sin(self.phase * 2.5) * r * 0.045
            elif state in ("sleeping", "dizzy"):
                slit_color = QColor(184, 198, 223)
            # A few paint-safe passes provide a subtle luminous edge without QGraphicsEffect.
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(slit_color.red(), slit_color.green(), slit_color.blue(), 28), max(7.0, r * 0.23), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(cx - slit_half, slit_y), QPointF(cx + slit_half, slit_y))
            p.setPen(QPen(QColor(slit_color.red(), slit_color.green(), slit_color.blue(), 85), max(4.5, r * 0.15), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(cx - slit_half, slit_y), QPointF(cx + slit_half, slit_y))
            p.setPen(QPen(slit_color, max(3.0, r * 0.105), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(cx - slit_half, slit_y), QPointF(cx + slit_half, slit_y))
        # A tiny status port sits just below the visor.
        port_color = QColor(255, 128, 160) if state in ("error", "annoyed") else QColor(111, 232, 250, 220)
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(port_color)
        p.drawRoundedRect(QRectF(cx-r*0.075, cy+r*0.40+bob, r*0.15, r*0.045), r*0.025, r*0.025)
        # status accent
        accent = {"listening":PALETTE["blue"], "speaking":PALETTE["peach"], "error":PALETTE["red"], "finished":PALETTE["mint"], "working":PALETTE["purple"], "dancing":"#ffad38"}.get(state)
        if accent:
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(accent)); p.drawEllipse(cx+r*.57, cy-r*.56+bob, max(6,r*.20), max(6,r*.20))
        # Small, paint-safe cosmetics inspired by the reference's swappable orb outfits.
        outfit = getattr(self, "outfit", "classic")
        if outfit == "woolly":
            p.setPen(QPen(QColor(45, 34, 71), max(1.0, side*0.014)))
            p.setBrush(QBrush(QColor(117, 111, 207)))
            p.drawRoundedRect(QRectF(cx-r*.78, cy-r*.72+bob, r*1.56, r*.27), r*.12, r*.12)
            p.setPen(QPen(QColor(195, 190, 255, 190), max(1.0, side*0.012)))
            p.drawLine(int(cx-r*.62), int(cy-r*.57+bob), int(cx+r*.62), int(cy-r*.57+bob))
        elif outfit == "pilot":
            p.setPen(QPen(QColor(37, 41, 63), max(1.0, side*0.018)))
            p.setBrush(QBrush(QColor(177, 190, 224)))
            p.drawRoundedRect(QRectF(cx-r*.90, cy-r*.34+bob, r*1.80, r*.22), r*.10, r*.10)
            p.setPen(QPen(QColor(212, 231, 248), max(1.0, side*0.016)))
            p.setBrush(QBrush(QColor(67, 101, 149, 190)))
            p.drawRoundedRect(QRectF(cx-r*.63, cy-r*.30+bob, r*1.26, r*.17), r*.08, r*.08)
        elif outfit == "stealth":
            p.setPen(QPen(QColor(50, 38, 85), max(1.0, side*0.016)))
            p.setBrush(QBrush(QColor(18, 22, 38, 230)))
            p.drawRoundedRect(QRectF(cx-r*.72, eye_y-r*.26, r*1.44, r*.52), r*.22, r*.22)
            p.setPen(QPen(QColor(111, 232, 250, 230), max(1.0, side*0.025), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(cx-r*.34, eye_y), QPointF(cx+r*.34, eye_y))
        if self.state == "dancing":
            p.restore()
        p.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            now = time.monotonic()
            self._tap_count = self._tap_count + 1 if now - self._last_tap <= 1.2 else 1
            self._last_tap = now
            if self._tap_count >= 3:
                self._tap_count = 0
                self.set_state("dizzy")
                QTimer.singleShot(1500, lambda: self.set_state("greeting") if self.state == "dizzy" else None)
            else:
                self.update()
            event.accept()
            return
        super().mousePressEvent(event)


class CrimsonCompanionWidget(QWidget):
    """An original, stateful anime-inspired companion portrait.

    The widget deliberately has no dependency on a specific licensed character.  When a
    project-owned transparent portrait is present, it is used as the centre artwork;
    otherwise the small vector illustration below keeps the UI polished and functional.
    The public state/outfit API mirrors :class:`OrbFaceWidget` so the app can move to this
    companion without rewriting its voice and agent state plumbing.
    """

    _STATE_ALIASES = {
        "thinking": "working",
        "processing": "working",
        "ready": "greeting",
        "idle": "greeting",
        "done": "finished",
    }

    _STATE_COLORS = {
        "greeting": QColor("#35D7D1"),
        "finished": QColor("#9DE6C5"),
        "listening": QColor("#76DDF5"),
        "working": QColor("#B89BFF"),
        "speaking": QColor("#FF9AAE"),
        "dancing": QColor("#FFC46B"),
        "error": QColor("#FF718B"),
        "sleeping": QColor("#A6A0BD"),
        "annoyed": QColor("#FF718B"),
    }

    def __init__(self, parent=None, state: str = "greeting"):
        super().__init__(parent)
        self.state = self._normalise_state(state)
        self.outfit = "classic"
        self.phase = 0.0
        self._asset = QPixmap()
        self._asset_checked = False
        # The same companion is also used in the compact always-on capsule.
        self.setMinimumSize(24, 24)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(42)

    @classmethod
    def _normalise_state(cls, state: str) -> str:
        state = str(state or "greeting").strip().lower()
        return cls._STATE_ALIASES.get(state, state if state in cls._STATE_COLORS else "greeting")

    def set_state(self, state: str):
        self.state = self._normalise_state(state)
        self.update()

    def set_outfit(self, outfit: str):
        self.outfit = str(outfit or "classic").strip().lower()
        self.update()

    def _tick(self):
        self.phase += 0.060
        self.update()

    def _load_asset(self) -> QPixmap:
        if not self._asset_checked:
            self._asset_checked = True
            asset_path = Path(__file__).resolve().parents[1] / "assets" / "hatsune_miku_full.png"
            if asset_path.is_file():
                candidate = QPixmap(str(asset_path))
                if not candidate.isNull():
                    self._asset = candidate
        return self._asset

    @staticmethod
    def _with_alpha(color: QColor, alpha: int) -> QColor:
        result = QColor(color)
        result.setAlpha(max(0, min(255, alpha)))
        return result

    def _draw_activity_ring(self, painter: QPainter, center: QPointF, radius: float, accent: QColor):
        state = self.state
        pulse = 0.5 + 0.5 * math.sin(self.phase * (4.2 if state == "listening" else 2.4))
        if state == "sleeping":
            pulse = 0.12
        if state == "dancing":
            pulse = 0.5 + 0.5 * math.sin(self.phase * 6.5)

        halo = QRadialGradient(center, radius * (1.50 + pulse * 0.14))
        halo.setColorAt(0.0, self._with_alpha(accent, 52 + int(28 * pulse)))
        halo.setColorAt(0.52, self._with_alpha(accent, 15 + int(18 * pulse)))
        halo.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(halo))
        painter.drawEllipse(center, radius * (1.48 + pulse * 0.12), radius * (1.48 + pulse * 0.12))

        painter.save()
        painter.translate(center)
        painter.rotate(self.phase * (15 if state != "sleeping" else 4))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(self._with_alpha(accent, 135), max(1.2, radius * 0.026), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        ring = QRectF(-radius * 1.10, -radius * 1.10, radius * 2.20, radius * 2.20)
        span = 112 if state in ("listening", "speaking") else 76
        painter.drawArc(ring, 18 * 16, span * 16)
        painter.setPen(QPen(self._with_alpha(accent, 84), max(1.0, radius * 0.017), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(ring, 205 * 16, 48 * 16)
        painter.restore()

        if state == "listening":
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(self._with_alpha(accent, 115), max(1.0, radius * 0.017)))
            for index in range(2):
                extra = radius * (1.20 + index * 0.11 + pulse * 0.04)
                painter.drawEllipse(center, extra, extra)
        elif state == "speaking":
            painter.setPen(QPen(self._with_alpha(accent, 165), max(1.4, radius * 0.032), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            for index in range(4):
                angle = (index / 3.0 - 0.5) * 1.12
                length = radius * (0.16 + 0.18 * (0.5 + 0.5 * math.sin(self.phase * 5.0 + index)))
                start = QPointF(center.x() + math.sin(angle) * radius * 1.16, center.y() + math.cos(angle) * radius * 1.16)
                end = QPointF(start.x() + math.sin(angle) * length, start.y() + math.cos(angle) * length)
                painter.drawLine(start, end)
        elif state == "working":
            painter.setPen(Qt.PenStyle.NoPen)
            for index in range(3):
                angle = self.phase * 2.2 + index * (math.tau / 3)
                dot = QPointF(center.x() + math.cos(angle) * radius * 1.22, center.y() + math.sin(angle) * radius * 1.22)
                painter.setBrush(self._with_alpha(accent, 115 + index * 35))
                painter.drawEllipse(dot, max(2.1, radius * 0.045), max(2.1, radius * 0.045))

    def _draw_vector_companion(self, painter: QPainter, rect: QRectF, accent: QColor):
        """Draw a compact, original adult companion—never a character copy or sexualized art."""
        side = min(rect.width(), rect.height())
        cx = rect.center().x()
        top = rect.top()
        bob = math.sin(self.phase * (3.2 if self.state == "dancing" else 1.0)) * side * (0.024 if self.state != "sleeping" else 0.008)
        face = QRectF(cx - side * 0.22, top + side * 0.17 + bob, side * 0.44, side * 0.48)

        # Simplified shoulders keep the fallback a professional bust portrait rather than a
        # body-focused illustration.
        outfit_fill = {
            "pilot": QColor("#30435E"),
            "stealth": QColor("#242132"),
            "woolly": QColor("#645378"),
        }.get(self.outfit, QColor("#153A42"))
        shoulder = QPainterPath()
        shoulder.moveTo(cx - side * 0.41, top + side * 0.95)
        shoulder.cubicTo(cx - side * 0.35, top + side * 0.71, cx - side * 0.20, top + side * 0.66, cx, top + side * 0.67)
        shoulder.cubicTo(cx + side * 0.20, top + side * 0.66, cx + side * 0.35, top + side * 0.71, cx + side * 0.41, top + side * 0.95)
        shoulder.closeSubpath()
        painter.setPen(QPen(QColor("#9E587E"), max(1.0, side * 0.012)))
        painter.setBrush(outfit_fill)
        painter.drawPath(shoulder)

        # A loose crimson hairstyle is intentionally generic and sits behind the face.
        hair = QPainterPath()
        hair.moveTo(cx - side * 0.31, top + side * 0.56 + bob)
        hair.cubicTo(cx - side * 0.40, top + side * 0.26 + bob, cx - side * 0.27, top + side * 0.05 + bob, cx, top + side * 0.07 + bob)
        hair.cubicTo(cx + side * 0.30, top + side * 0.04 + bob, cx + side * 0.40, top + side * 0.30 + bob, cx + side * 0.31, top + side * 0.78 + bob)
        hair.cubicTo(cx + side * 0.22, top + side * 0.91 + bob, cx + side * 0.13, top + side * 0.78 + bob, cx, top + side * 0.70 + bob)
        hair.cubicTo(cx - side * 0.12, top + side * 0.80 + bob, cx - side * 0.23, top + side * 0.91 + bob, cx - side * 0.31, top + side * 0.56 + bob)
        hair.closeSubpath()
        hair_gradient = QRadialGradient(cx - side * 0.11, top + side * 0.20 + bob, side * 0.72)
        hair_gradient.setColorAt(0.0, QColor("#5BE1D9"))
        hair_gradient.setColorAt(0.50, QColor("#078C94"))
        hair_gradient.setColorAt(1.0, QColor("#10363D"))
        painter.setPen(QPen(QColor("#9AF9F1"), max(1.0, side * 0.012)))
        painter.setBrush(QBrush(hair_gradient))
        painter.drawPath(hair)

        skin = QRadialGradient(cx - side * 0.07, top + side * 0.31 + bob, side * 0.45)
        skin.setColorAt(0.0, QColor("#FFE5DD"))
        skin.setColorAt(0.67, QColor("#F2B8B2"))
        skin.setColorAt(1.0, QColor("#C67C81"))
        painter.setPen(QPen(QColor("#24545B"), max(1.0, side * 0.009)))
        painter.setBrush(QBrush(skin))
        painter.drawEllipse(face)

        # A small swept fringe prevents the image from looking like a generic emoji while
        # staying distinct from any named anime design.
        fringe = QPainterPath()
        fringe.moveTo(cx - side * 0.23, top + side * 0.31 + bob)
        fringe.cubicTo(cx - side * 0.14, top + side * 0.10 + bob, cx + side * 0.18, top + side * 0.10 + bob, cx + side * 0.25, top + side * 0.28 + bob)
        fringe.cubicTo(cx + side * 0.09, top + side * 0.19 + bob, cx - side * 0.01, top + side * 0.34 + bob, cx - side * 0.16, top + side * 0.26 + bob)
        fringe.cubicTo(cx - side * 0.13, top + side * 0.38 + bob, cx - side * 0.19, top + side * 0.42 + bob, cx - side * 0.23, top + side * 0.31 + bob)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#A62D55"))
        painter.drawPath(fringe)

        eye_y = top + side * 0.44 + bob
        eye_open = self.state not in ("sleeping", "annoyed")
        if eye_open:
            for shift in (-0.105, 0.105):
                painter.setPen(QPen(QColor("#633446"), max(1.0, side * 0.014)))
                painter.setBrush(QColor("#FDF9FF"))
                painter.drawEllipse(QPointF(cx + side * shift, eye_y), side * 0.050, side * 0.033)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#5E9B94"))
                painter.drawEllipse(QPointF(cx + side * shift, eye_y), side * 0.019, side * 0.023)
        else:
            painter.setPen(QPen(QColor("#7A4053"), max(1.0, side * 0.016), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(QPointF(cx - side * 0.15, eye_y), QPointF(cx - side * 0.06, eye_y + side * 0.01))
            painter.drawLine(QPointF(cx + side * 0.06, eye_y + side * 0.01), QPointF(cx + side * 0.15, eye_y))

        mouth_y = top + side * 0.57 + bob
        smile = -side * (0.022 if self.state in ("greeting", "finished", "speaking", "dancing") else 0.007)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor("#187E84"), max(1.0, side * 0.011), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        mouth = QPainterPath()
        mouth.moveTo(cx - side * 0.052, mouth_y)
        mouth.quadTo(cx, mouth_y - smile, cx + side * 0.052, mouth_y)
        painter.drawPath(mouth)

        # Fine light accents distinguish the selected outfit without adding themed IP details.
        if self.outfit == "pilot":
            painter.setPen(QPen(QColor("#B9D6E4"), max(1.0, side * 0.018)))
            painter.drawLine(QPointF(cx - side * 0.26, top + side * 0.72), QPointF(cx + side * 0.26, top + side * 0.72))
        elif self.outfit == "woolly":
            painter.setPen(QPen(QColor("#E8C6F1"), max(1.0, side * 0.014), Qt.PenStyle.DotLine))
            painter.drawLine(QPointF(cx - side * 0.25, top + side * 0.78), QPointF(cx + side * 0.25, top + side * 0.78))
        elif self.outfit == "stealth":
            painter.setPen(QPen(self._with_alpha(accent, 160), max(1.0, side * 0.012)))
            painter.drawLine(QPointF(cx - side * 0.26, top + side * 0.78), QPointF(cx + side * 0.26, top + side * 0.78))

    def _draw_asset(self, painter: QPainter, rect: QRectF) -> bool:
        asset = self._load_asset()
        if asset.isNull():
            return False
        target_height = max(1, int(rect.height() * 0.96))
        target_width = max(1, int(rect.width() * 0.92))
        rendered = asset.scaled(target_width, target_height, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        target = QRectF(rect.center().x() - rendered.width() / 2, rect.bottom() - rendered.height(), rendered.width(), rendered.height())
        painter.drawPixmap(target.toRect(), rendered)
        return True

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        width, height = self.width(), self.height()
        side = min(width, height)
        center = QPointF(width / 2, height / 2 - side * 0.02)
        radius = side * 0.36
        accent = self._STATE_COLORS.get(self.state, self._STATE_COLORS["greeting"])

        self._draw_activity_ring(painter, center, radius, accent)
        portrait = QRectF(width * 0.12, height * 0.07, width * 0.76, height * 0.86)
        if not self._draw_asset(painter, portrait):
            self._draw_vector_companion(painter, portrait, accent)

        # A small visual status bead means the state is still readable at island size.
        bead_radius = max(3.1, side * 0.043)
        bead_center = QPointF(width * 0.79, height * 0.18)
        painter.setPen(QPen(self._with_alpha(QColor("#FFFFFF"), 125), max(1.0, side * 0.010)))
        painter.setBrush(accent)
        painter.drawEllipse(bead_center, bead_radius, bead_radius)
        painter.end()

class MikuMiniAvatar(QWidget):
    """Small circular crop of the supplied transparent Miku artwork for the island."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.state = "greeting"
        self.phase = 0.0
        asset = Path(__file__).resolve().parents[1] / "assets" / "hatsune_miku_full.png"
        source = QPixmap(str(asset)) if asset.exists() else QPixmap()
        if not source.isNull():
            w, h = source.width(), source.height()
            self.head = source.copy(int(w * .23), 0, int(w * .54), int(h * .29))
        else:
            self.head = QPixmap()
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.timer = QTimer(self); self.timer.setInterval(45); self.timer.timeout.connect(self._tick); self.timer.start()

    def _tick(self):
        self.phase += .07 if self.state == "dancing" else .035
        self.update()

    def set_state(self, state):
        self.state = str(state or "greeting").lower(); self.update()

    def set_outfit(self, _outfit):
        self.update()

    def paintEvent(self, event):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        side = min(self.width(), self.height())
        rect = QRectF((self.width()-side)/2, (self.height()-side)/2, side, side)
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor("#15383D")); p.drawEllipse(rect)
        if not self.head.isNull():
            path = QPainterPath(); path.addEllipse(rect.adjusted(1,1,-1,-1)); p.setClipPath(path)
            bob = math.sin(self.phase * (2.2 if self.state == "dancing" else 1.0)) * (1.5 if self.state in ("speaking", "dancing") else .6)
            p.translate(0, bob)
            scaled = self.head.scaled(int(side*1.18), int(side*1.18), Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
            p.drawPixmap(int(rect.center().x()-scaled.width()/2), int(rect.center().y()-scaled.height()/2), scaled)
        p.end()


class DynamicIsland(QFrame):
    """Animated iOS-inspired assistant pill with inline text and voice controls."""
    activated = Signal()
    quit_requested = Signal()
    media_requested = Signal(str)
    message_requested = Signal(str)
    voice_requested = Signal()
    attachment_requested = Signal()
    quick_action_requested = Signal(str)
    timer_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setObjectName("dynamicIslandWindow")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self._expanded = False
        self._language = "en"
        self._response_text = ""
        self._timer_visible = False
        self._music_playing = False
        self.resize(246, 48)
        self.setMinimumSize(232, 46)
        self.setMaximumSize(660, 410)
        self._geometry_animation = QPropertyAnimation(self, b"geometry", self)
        self._geometry_animation.setDuration(360)
        self._geometry_animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        root = QVBoxLayout(self); root.setContentsMargins(0, 0, 0, 0); root.setSpacing(0)
        self.surface = QFrame(); self.surface.setObjectName("islandSurface")
        self.surface.setStyleSheet("""
            QFrame#islandSurface { background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #0B151B,stop:0.55 #111F26,stop:1 #142B31); border:1px solid #24464B; border-radius:22px; }
            QLabel { background:transparent; border:none; }
            QPushButton#islandButton { background:#17252D; color:#F4FBFC; border:1px solid #31545B; border-radius:15px; padding:0; font-size:14px; font-weight:700; }
            QPushButton#islandButton:hover { background:#1C454B; border-color:#91A5AA; }
            QPushButton#islandPrimary { background:#8BF4EC; color:#1C454B; border:none; border-radius:16px; padding:0; font-size:16px; font-weight:900; }
            QPushButton#islandPrimary:hover { background:#F4FBFC; }
            QPushButton#islandVoice { background:#14272E; color:#8BF4EC; border:1px solid #91A5AA; border-radius:16px; padding:0; font-size:16px; }
            QPushButton#islandVoice:hover { background:#1C454B; }
            QPushButton#islandQuick { background:transparent; color:#91A5AA; border:1px solid #1C454B; border-radius:10px; padding:4px 9px; font-size:10px; font-weight:700; }
            QPushButton#islandQuick:hover, QPushButton#islandQuick:checked { background:#14272E; color:#8BF4EC; border-color:#91A5AA; }
            QLineEdit#islandInput { background:#101A21; color:#F4FBFC; border:1px solid #31545B; border-radius:16px; padding:8px 13px; min-height:22px; font-size:13px; }
            QLineEdit#islandInput:focus { border:1px solid #8BF4EC; background:#17252D; }
        """)
        root.addWidget(self.surface)
        # Avoid QGraphicsEffect on this translucent always-on-top window. On some
        # Windows/Qt GPU combinations, effect-source pixmaps and animated child
        # widgets race during hover repaint and produce inactive-QPainter warnings.
        # The gradient and border provide the visual depth without a paint effect.
        surface_layout = QVBoxLayout(self.surface); surface_layout.setContentsMargins(11, 7, 11, 9); surface_layout.setSpacing(9)

        top = QHBoxLayout(); top.setContentsMargins(0, 0, 0, 0); top.setSpacing(10)
        self.orb = MikuMiniAvatar(); self.orb.setFixedSize(28, 28); top.addWidget(self.orb)
        self.text_col = QWidget(); self.text_col.setStyleSheet("background:transparent;")
        tc = QVBoxLayout(self.text_col); tc.setContentsMargins(0, 0, 0, 0); tc.setSpacing(1)
        self.status = QLabel("HATSUNE MIKU"); self.status.setStyleSheet("color:#8BF4EC;font-size:9px;font-weight:900;letter-spacing:1.3px;background:transparent;")
        self.subtitle = QLabel("Your AI, one tap away"); self.subtitle.setMaximumWidth(280); self.subtitle.setStyleSheet("color:#EAF7F8;font-size:12px;background:transparent;")
        tc.addWidget(self.status); tc.addWidget(self.subtitle); top.addWidget(self.text_col, 1)
        self.compact_status = QLabel("MIKU  ·  READY")
        self.compact_status.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        self.compact_status.setStyleSheet("color:#7DE6E0;font-size:9px;font-weight:900;letter-spacing:.4px;background:transparent;")
        top.addWidget(self.compact_status, 1)
        self.open_dashboard = QPushButton("↗"); self.open_dashboard.setObjectName("islandButton"); self.open_dashboard.setFixedSize(28, 28)
        self.open_dashboard.setToolTip("Open Hatsune Miku dashboard"); self.open_dashboard.clicked.connect(self.activated.emit); top.addWidget(self.open_dashboard)
        self.expand_button = QPushButton("⌄"); self.expand_button.setObjectName("islandButton"); self.expand_button.setFixedSize(28, 28)
        self.expand_button.setToolTip("Expand quick chat"); self.expand_button.clicked.connect(self.toggle_expanded); top.addWidget(self.expand_button)
        surface_layout.addLayout(top)

        self.response_label = QLabel("")
        self.response_label.setObjectName("islandResponse")
        self.response_label.setWordWrap(True)
        self.response_label.setTextFormat(Qt.TextFormat.PlainText)
        self.response_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.response_label.setMinimumHeight(0)
        self.response_label.setMaximumHeight(88)
        self.response_label.setStyleSheet("QLabel#islandResponse { background:#101A21; color:#F4FBFC; border:1px solid #1C454B; border-radius:15px; padding:10px 12px; font-size:12px; }")
        self.response_label.hide()
        surface_layout.addWidget(self.response_label)

        quick_row = QGridLayout(); quick_row.setContentsMargins(0, 0, 0, 0); quick_row.setHorizontalSpacing(5); quick_row.setVerticalSpacing(4)
        self.quick_action_buttons = {}
        quick_actions = [("home", "Home"), ("ai", "AI Chat"), ("today", "Today"), ("stats", "Stats"),
                         ("apps", "Apps"), ("shelf", "＋ File"), ("timer", "Timer"), ("settings", "Settings")]
        for idx, (key, label) in enumerate(quick_actions):
            b = QPushButton(label); b.setObjectName("islandQuick"); b.setCheckable(False); b.setFixedHeight(25)
            b.clicked.connect(lambda checked=False, value=key: self.quick_action_requested.emit(value))
            quick_row.addWidget(b, idx // 4, idx % 4); self.quick_action_buttons[key] = b
        self.quick_row_widget = QWidget(); self.quick_row_widget.setStyleSheet("background:transparent;"); self.quick_row_widget.setLayout(quick_row)
        self.quick_row_widget.setMaximumHeight(56)
        surface_layout.addWidget(self.quick_row_widget)

        media_row = QHBoxLayout(); media_row.setContentsMargins(0, 0, 0, 0); media_row.setSpacing(7)
        self.media_icon = QLabel("♫")
        self.media_icon.setFixedSize(34, 34)
        self.media_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.media_icon.setStyleSheet("background:#8BF4EC;color:#1C454B;border-radius:10px;font-size:20px;font-weight:800;")
        media_row.addWidget(self.media_icon)
        media_text = QVBoxLayout(); media_text.setSpacing(1); media_text.setContentsMargins(0, 0, 0, 0)
        self.media_title = QLabel("Your favourite song")
        self.media_title.setStyleSheet("color:#F4FBFC;background:transparent;font-size:11px;font-weight:700;")
        self.media_subtitle = QLabel("From any player on your PC")
        self.media_subtitle.setStyleSheet("color:#91A5AA;background:transparent;font-size:10px;")
        media_text.addWidget(self.media_title); media_text.addWidget(self.media_subtitle)
        media_row.addLayout(media_text, 1)
        self.media_prev = QPushButton("|◀"); self.media_prev.setObjectName("islandButton"); self.media_prev.setFixedSize(28, 28); self.media_prev.setToolTip("Previous track"); self.media_prev.clicked.connect(lambda: self.media_requested.emit("previous")); media_row.addWidget(self.media_prev)
        self.media_play = QPushButton("▶"); self.media_play.setObjectName("islandButton"); self.media_play.setFixedSize(30, 28); self.media_play.setToolTip("Play"); self.media_play.clicked.connect(lambda: self.media_requested.emit("play")); media_row.addWidget(self.media_play)
        self.media_pause = QPushButton("Ⅱ"); self.media_pause.setObjectName("islandPrimary"); self.media_pause.setFixedSize(32, 28); self.media_pause.setToolTip("Pause music"); self.media_pause.clicked.connect(lambda: self.media_requested.emit("pause")); media_row.addWidget(self.media_pause)
        self.media_next = QPushButton("▶|"); self.media_next.setObjectName("islandButton"); self.media_next.setFixedSize(28, 28); self.media_next.setToolTip("Next track"); self.media_next.clicked.connect(lambda: self.media_requested.emit("next")); media_row.addWidget(self.media_next)
        self.media_row_widget = QWidget(); self.media_row_widget.setStyleSheet("background:transparent;"); self.media_row_widget.setLayout(media_row)
        surface_layout.addWidget(self.media_row_widget)

        timer_row = QHBoxLayout(); timer_row.setContentsMargins(0, 0, 0, 0); timer_row.setSpacing(5)
        self.island_timer_label = QLabel("25:00"); self.island_timer_label.setStyleSheet("color:#8BF4EC;font-size:12px;font-weight:800;font-variant-numeric:tabular-nums;background:transparent;")
        timer_row.addWidget(self.island_timer_label)
        for label, action in (("5m", "set:5"), ("15m", "set:15"), ("25m", "set:25"), ("▶", "start"), ("Ⅱ", "pause"), ("↺", "reset")):
            b = QPushButton(label); b.setObjectName("islandQuick"); b.setFixedHeight(27)
            b.clicked.connect(lambda checked=False, value=action: self.timer_requested.emit(value))
            timer_row.addWidget(b)
        self.timer_row_widget = QWidget(); self.timer_row_widget.setStyleSheet("background:transparent;"); self.timer_row_widget.setLayout(timer_row)
        self.timer_row_widget.hide(); surface_layout.addWidget(self.timer_row_widget)

        composer = QHBoxLayout(); composer.setContentsMargins(0, 0, 0, 0); composer.setSpacing(6)
        self.attachment_button = QPushButton("＋"); self.attachment_button.setObjectName("islandButton"); self.attachment_button.setFixedSize(32, 32)
        self.attachment_button.setToolTip("Attach a file for summary, explanation or solving"); self.attachment_button.clicked.connect(self.attachment_requested.emit); composer.addWidget(self.attachment_button)
        self.message_input = QLineEdit(); self.message_input.setObjectName("islandInput"); self.message_input.setPlaceholderText("Message Hatsune Miku…")
        self.message_input.returnPressed.connect(self.send_message); composer.addWidget(self.message_input, 1)
        self.voice_button = QPushButton("Mic"); self.voice_button.setObjectName("islandVoice"); self.voice_button.setFixedSize(46, 34)
        self.voice_button.setToolTip("Talk to Hatsune Miku"); self.voice_button.clicked.connect(self.voice_requested.emit); composer.addWidget(self.voice_button)
        self.send_button = QPushButton("↑"); self.send_button.setObjectName("islandPrimary"); self.send_button.setFixedSize(34, 34)
        self.send_button.setToolTip("Send message"); self.send_button.clicked.connect(self.send_message); composer.addWidget(self.send_button)
        self.composer_row = QWidget(); self.composer_row.setStyleSheet("background:transparent;"); self.composer_row.setLayout(composer)
        surface_layout.addWidget(self.composer_row)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self.show_context_menu)
        self._apply_expanded_state(animate=False)

    def send_message(self):
        text = self.message_input.text().strip()
        if not text:
            return
        self.message_input.clear()
        self.expand()
        self.set_state("working", "Thinking…" if self._language == "en" else "جاري التفكير…")
        self.message_requested.emit(text)

    def _target_geometry(self, width, height):
        try:
            from PySide6.QtGui import QGuiApplication
            screen = QGuiApplication.primaryScreen()
            if screen:
                geo = screen.availableGeometry()
                width = min(width, max(240, geo.width() - 24))
                # Pin to the display's top edge like a MacBook-style live capsule.
                return QRect(geo.x() + (geo.width() - width) // 2, geo.y() + 8, width, height)
        except Exception:
            pass
        return QRect(self.x(), self.y(), width, height)

    def _apply_expanded_state(self, animate=True):
        if not self._expanded:
            width, height = 246, 48
        else:
            width = 520
            height = 282 + (66 if self._response_text else 0) + (36 if self._timer_visible else 0)
        target = self._target_geometry(width, height)
        self.text_col.setVisible(self._expanded)
        self.compact_status.setVisible(not self._expanded)
        self.open_dashboard.setVisible(self._expanded)
        self.composer_row.setVisible(self._expanded)
        self.quick_row_widget.setVisible(self._expanded)
        self.media_row_widget.setVisible(self._expanded)
        self.timer_row_widget.setVisible(self._expanded and self._timer_visible)
        self.response_label.setVisible(self._expanded and bool(self._response_text))
        self.expand_button.setText("⌃" if self._expanded else "⌄")
        self.expand_button.setToolTip("Collapse island" if self._expanded else "Expand quick chat")
        self.orb.setFixedSize(32 if self._expanded else 26, 32 if self._expanded else 26)
        radius = 22 if not self._expanded else 27
        self.surface.setStyleSheet(f"""
            QFrame#islandSurface {{ background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #0B151B,stop:0.55 #111F26,stop:1 #142B31); border:1px solid #24464B; border-radius:{radius}px; }}
            QLabel {{ background:transparent; border:none; }}
            QLabel#islandResponse {{ background:#101A21; color:#F4FBFC; border:1px solid #1C454B; border-radius:15px; padding:9px 12px; font-size:12px; }}
            QPushButton#islandButton {{ background:#1B3037; color:#F4FBFC; border:none; border-radius:16px; padding:0; font-size:14px; font-weight:700; }}
            QPushButton#islandButton:hover {{ background:#1C454B; border-color:#91A5AA; }}
            QPushButton#islandPrimary {{ background:#8BF4EC; color:#1C454B; border:none; border-radius:15px; padding:0; font-size:15px; font-weight:900; }}
            QPushButton#islandPrimary:hover {{ background:#F4FBFC; }}
            QPushButton#islandVoice {{ background:#19373B; color:#8BF4EC; border:none; border-radius:18px; padding:0; font-size:15px; }}
            QPushButton#islandVoice:hover {{ background:#1C454B; }}
            QPushButton#islandQuick {{ background:#100b08; color:#8BF4EC; border:1px solid #1C454B; border-radius:10px; padding:3px 6px; font-size:10px; font-weight:700; }}
            QPushButton#islandQuick:hover, QPushButton#islandQuick:checked {{ background:#14272E; color:#8BF4EC; border-color:#91A5AA; }}
            QLineEdit#islandInput {{ background:#101A21; color:#F4FBFC; border:none; border-radius:18px; padding:8px 14px; min-height:22px; font-size:12px; }}
            QLineEdit#islandInput:focus {{ border:1px solid #8BF4EC; background:#17252D; }}
        """)
        if animate and self.isVisible():
            self._geometry_animation.stop()
            self._geometry_animation.setStartValue(self.geometry())
            self._geometry_animation.setEndValue(target)
            self._geometry_animation.start()
        else:
            self.setGeometry(target)

    def set_timer_visible(self, visible: bool):
        self._timer_visible = bool(visible)
        if self._timer_visible and not self._expanded:
            self._expanded = True
        self.timer_row_widget.setVisible(self._expanded and self._timer_visible)
        self._apply_expanded_state(animate=True)

    def set_timer_text(self, text: str):
        self.island_timer_label.setText(str(text))

    def set_media_playing(self, playing: bool):
        self._music_playing = bool(playing)
        self.media_play.setEnabled(True)
        self.media_pause.setEnabled(True)
        self.media_title.setText("Music playing · Hatsune Miku is dancing" if playing and self._language == "en" else ("الموسيقى تعمل · ميكو ترقص" if playing else ("Your favourite song" if self._language == "en" else "أغنيتك المفضلة")))
        self.orb.set_state("dancing" if playing else "greeting")

    def expand(self):
        if not self._expanded:
            self._expanded = True
            self._apply_expanded_state(animate=True)

    def show_response(self, text: str, state: str = "finished"):
        """Display the final assistant reply in the island without opening the dashboard."""
        self._response_text = (text or "").strip()
        if len(self._response_text) > 560:
            self._response_text = self._response_text[:557].rstrip() + "…"
        self.response_label.setText(self._response_text)
        arabic_count = sum(1 for ch in self._response_text if "\u0600" <= ch <= "\u06ff" and ch.isalpha())
        latin_count = sum(1 for ch in self._response_text if ch.isascii() and ch.isalpha())
        rtl = arabic_count > latin_count
        self.response_label.setLayoutDirection(Qt.LayoutDirection.RightToLeft if rtl else Qt.LayoutDirection.LeftToRight)
        self.response_label.setAlignment((Qt.AlignmentFlag.AlignRight if rtl else Qt.AlignmentFlag.AlignLeft) | Qt.AlignmentFlag.AlignVCenter)
        self.expand()
        self._apply_expanded_state(animate=True)
        if self._music_playing and state == "finished":
            state = "dancing"
        self.set_state(state, "Reply ready" if self._language == "en" else "الرد جاهز")

    def toggle_expanded(self):
        self._expanded = not self._expanded
        self._apply_expanded_state(animate=True)

    def set_outfit(self, outfit: str):
        self.orb.set_outfit(outfit)

    def set_language(self, language: str):
        self._language = language if language in ("ar", "en") else "en"
        self.message_input.setPlaceholderText("راسل ميكو…" if self._language == "ar" else "Message Hatsune Miku…")
        self.open_dashboard.setToolTip("فتح لوحة ميكو" if self._language == "ar" else "Open Hatsune Miku dashboard")
        self.voice_button.setToolTip("تحدث مع ميكو" if self._language == "ar" else "Talk to Hatsune Miku")
        self.attachment_button.setToolTip("إرفاق ملف للتلخيص أو الشرح أو الحل" if self._language == "ar" else "Attach a file to summarize, explain, or solve")
        self.send_button.setToolTip("إرسال الرسالة" if self._language == "ar" else "Send message")
        labels = {
            "home": ("الرئيسية", "Home"), "ai": ("محادثة AI", "AI Chat"),
            "today": ("اليوم", "Today"), "stats": ("الإحصائيات", "Stats"),
            "apps": ("التطبيقات", "Apps"), "shelf": ("＋ ملف", "＋ File"),
            "timer": ("المؤقت", "Timer"), "settings": ("الإعدادات", "Settings")
        }
        for key, button in getattr(self, "quick_action_buttons", {}).items():
            names = labels.get(key)
            if names:
                button.setText(names[0] if self._language == "ar" else names[1])

    def show_context_menu(self, pos):
        menu = QMenu(self)
        menu.setStyleSheet("QMenu { background:#071116; color:#F4FBFC; border:1px solid #31545B; border-radius:16px; padding:8px; } QMenu::item { padding:11px 32px 11px 14px; margin:2px; border-radius:9px; } QMenu::item:selected { background:#8BF4EC; color:#1C454B; } QMenu::separator { height:1px; background:#31545B; margin:6px 8px; }")
        show_action = menu.addAction("Open Hatsune Miku dashboard")
        talk_action = menu.addAction("Talk to Hatsune Miku")
        menu.addSeparator()
        quit_action = menu.addAction("Quit Hatsune Miku")
        chosen = menu.exec(self.mapToGlobal(pos))
        if chosen == show_action:
            self.activated.emit()
        elif chosen == talk_action:
            self.voice_requested.emit()
        elif chosen == quit_action:
            self.quit_requested.emit()

    def place_top_center(self):
        width, height = (520, 348 + (36 if self._timer_visible else 0)) if self._expanded and self._response_text else ((520, 282 + (36 if self._timer_visible else 0)) if self._expanded else (228, 32))
        self.setGeometry(self._target_geometry(width, height))

    def set_state(self, state: str, subtitle: str | None = None):
        labels = {
            "greeting": ("HATSUNE MIKU", "Your AI, one tap away", "هاتسوني ميكو", "مساعدتك بلمسة واحدة"),
            "working": ("THINKING", "Working on your request…", "أفكر", "أعمل على طلبك…"),
            "listening": ("LISTENING", "I’m listening", "أستمع", "أنا أسمعك"),
            "speaking": ("SPEAKING", "Talking to you", "أتحدث", "أتحدث معك"),
            "dancing": ("PLAYING", "Music is on", "تشغيل", "الموسيقى تعمل"),
            "error": ("NEEDS ATTENTION", "Check your model or audio", "يحتاج انتباهك", "تحقق من النموذج أو الصوت"),
            "finished": ("READY", "Done", "جاهز", "تم"),
            "annoyed": ("PAUSED", "Temporarily paused", "متوقف", "متوقف مؤقتًا"),
        }
        title_en, default_en, title_ar, default_ar = labels.get(state, ("HATSUNE MIKU", "Ready when you are", "هاتسوني ميكو", "أنا جاهزة"))
        title, default = (title_ar, default_ar) if self._language == "ar" else (title_en, default_en)
        details = (subtitle or default).strip()
        self.status.setText(title)
        self.subtitle.setText(details[:64] + ("…" if len(details) > 64 else ""))
        self.subtitle.setToolTip(details)
        compact_title = title.upper()
        compact_state = {"greeting":"READY", "working":"WORKING", "listening":"MIC ON", "speaking":"SPEAKING", "dancing":"PLAYING", "error":"ATTENTION", "finished":"DONE", "annoyed":"PAUSED"}.get(state, "READY")
        self.compact_status.setText(f"MIKU  ·  {compact_state if state == 'greeting' else compact_title}")
        self.orb.set_state(state)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle_expanded()
        super().mouseReleaseEvent(event)
