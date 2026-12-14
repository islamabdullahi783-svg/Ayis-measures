import random, socket, ssl, statistics, threading, time, urllib.request
from collections import deque
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.core.text import Label as CoreLabel
from kivy.graphics import Color, Ellipse, Line, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.widget import Widget

try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    CTX = ssl.create_default_context()
UA = {"User-Agent": "Mozilla/5.0"}

COLORS = [(0.5, 0.5, 0.5), (0.95, 0.2, 0.2), (0.95, 0.5, 0.15), (0.95, 0.8, 0.2), (0.5, 0.85, 0.3), (0.2, 0.9, 0.4)]
NAMES = ["No connection", "Very weak", "Weak", "Fair", "Good", "Excellent"]


def lv_low(v, cuts):   # lower value = better (ping, loss, page time)
    for i, c in enumerate(cuts):
        if v < c:
            return 5 - i
    return 1


def lv_high(v, cuts):  # higher value = better (speed)
    for i, c in enumerate(cuts):
        if v < c:
            return 1 + i
    return 5


def rate(med, p90, loss, web, speed):
    """Rating = the WEAKEST factor, so one bad thing can't hide behind good ones."""
    if med is None:
        return (0, "no replies")
    parts = [(lv_low(med, [60, 120, 200, 350]), "slow response"),
             (lv_low(p90, [150, 250, 400, 700]), "delay spikes"),
             (lv_low(loss, [0.5, 5.5, 10.5, 25.5]), "dropped packets")]
    if web is not None:
        parts.append((1 if web < 0 else lv_low(web, [300, 600, 1000, 2000]), "slow page loads"))
    if speed is not None:
        parts.append((lv_high(speed, [0.5, 2, 6, 15]), "low speed"))
    return min(parts)


def summary(samples):
    ok = [s for s in samples if s is not None]
    if not samples:
        return None, None, None, 0.0
    loss = 100.0 * (len(samples) - len(ok)) / len(samples)
    if not ok:
        return None, None, None, loss
    jit = statistics.mean([abs(a - b) for a, b in zip(ok, ok[1:])]) if len(ok) > 1 else 0.0
    return statistics.median(ok), sorted(ok)[int(0.9 * (len(ok) - 1))], jit, loss


def tcp_ping():
    t = time.time()
    try:
        s = socket.create_connection(("1.1.1.1", 443), timeout=2)
        s.close()
        return (time.time() - t) * 1000
    except Exception:
        return None


def http_time():
    t = time.time()
    try:
        req = urllib.request.Request("https://www.gstatic.com/generate_204", headers=UA)
        urllib.request.urlopen(req, timeout=4, context=CTX).read()
        return (time.time() - t) * 1000
    except Exception:
        return -1


def speed_sample():
    t, got = time.time(), 0
    try:
        req = urllib.request.Request("https://speed.cloudflare.com/__down?bytes=600000", headers=UA)
        with urllib.request.urlopen(req, timeout=6, context=CTX) as r:
            while True:
                b = r.read(65536)
                if not b:
                    break
                got += len(b)
        return got * 8 / max(time.time() - t, 0.001) / 1e6
    except Exception:
        return 0.0


class Bars(Widget):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.level = 0
        self.bind(pos=self.draw, size=self.draw)

    def set(self, lv):
        self.level = lv
        self.draw()

    def draw(self, *a):
        self.canvas.clear()
        n, gap = 5, dp(8)
        bw = (self.width - gap * (n - 1)) / n
        with self.canvas:
            for i in range(n):
                Color(*(COLORS[self.level] if i < self.level else (0.2, 0.22, 0.35)))
                Rectangle(pos=(self.x + i * (bw + gap), self.y), size=(bw, self.height * (i + 1) / n))


class Graph(Widget):
    """Live ping graph. Red bars mean a lost reply."""
    def __init__(self, **kw):
        super().__init__(**kw)
        self.data = []
        self.bind(pos=self.draw, size=self.draw)

    def set(self, d):
        self.data = d
        self.draw()

    def draw(self, *a):
        self.canvas.clear()
        with self.canvas:
            Color(0.08, 0.1, 0.2, 1)
            Rectangle(pos=self.pos, size=self.size)
            n, top, pts = max(len(self.data), 2), 500.0, []
            for i, v in enumerate(self.data):
                x = self.x + self.width * i / (n - 1)
                if v is None:
                    Color(1, 0.25, 0.25, 1)
                    Rectangle(pos=(x - dp(2), self.y), size=(dp(4), self.height))
                else:
                    pts += [x, self.y + self.height * min(v, top) / top]
            if len(pts) >= 4:
                Color(0.3, 0.9, 1, 1)
                Line(points=pts, width=dp(1.6))


class Rain(Widget):
    """Cyber background: falling code, glowing orbs and a scan line."""
    CH = "01<>{}[]/;+=#$%&*"
    L = 7

    def __init__(self, **kw):
        super().__init__(**kw)
        self.paused = False
        self.cols, self.orbs = [], []
        self.tex = []
        for c in self.CH:
            cl = CoreLabel(text=c, font_size=dp(16))
            cl.refresh()
            self.tex.append(cl.texture)
        self.cw, self.chh = dp(22), dp(18)
        self.bind(size=self.setup)
        Clock.schedule_interval(self.step, 1 / 20.0)

    def setup(self, *a):
        self.canvas.clear()
        w, h = max(self.width, 1), max(self.height, 1)
        self.cols, self.orbs = [], []
        with self.canvas:
            for k in range(int(w // self.cw)):
                items = []
                for i in range(self.L):
                    c = Color(0.2, 1, 0.6, 0)
                    t = random.choice(self.tex)
                    items.append((c, Rectangle(texture=t, size=t.size, pos=(0, -200))))
                self.cols.append([random.uniform(0, h * 1.5), random.uniform(dp(60), dp(160)), items])
            for _ in range(14):
                rgb = random.choice([(0.3, 0.8, 1), (0.7, 0.4, 1), (1, 0.4, 0.8)])
                Color(rgb[0], rgb[1], rgb[2], random.uniform(0.15, 0.35))
                sz = random.uniform(dp(6), dp(22))
                e = Ellipse(size=(sz, sz), pos=(random.uniform(0, w), random.uniform(0, h)))
                self.orbs.append([e, random.uniform(dp(8), dp(30)), random.uniform(-dp(10), dp(10))])
            Color(0.3, 0.9, 1, 0.12)
            self.scan = Rectangle(pos=(0, h), size=(w, dp(3)))
        self.sy = h

    def step(self, dt):
        if self.paused or not self.cols:
            return
        h = self.height
        for k, col in enumerate(self.cols):
            col[0] -= col[1] * dt
            if col[0] < -self.L * self.chh:
                col[0] = h + random.uniform(0, h * 0.6)
                col[1] = random.uniform(dp(60), dp(160))
            x = self.x + k * self.cw
            for i, (c, r) in enumerate(col[2]):
                y = col[0] + i * self.chh
                r.pos = (x, self.y + y)
                c.a = (0.45 if i == 0 else 0.2 * (1 - float(i) / self.L)) if 0 <= y <= h else 0
                if random.random() < 0.03:
                    t = random.choice(self.tex)
                    r.texture = t
                    r.size = t.size
        for o in self.orbs:
            e = o[0]
            x, y = e.pos
            y += o[1] * dt
            x += o[2] * dt
            if y > h:
                y = -e.size[1]
            if x > self.width:
                x = 0
            elif x < -e.size[0]:
                x = self.width
            e.pos = (x, y)
        self.sy -= dp(70) * dt
        if self.sy < 0:
            self.sy = h
        self.scan.pos = (self.x, self.y + self.sy)


def mk(text, sz=18, col=(1, 1, 1, 1), bold=False, hint=None):
    l = Label(text=text, font_size=dp(sz), color=col, bold=bold, halign="center", valign="middle")
    if hint:
        l.size_hint_y = hint
    l.bind(size=lambda w, _: setattr(w, "text_size", w.size))
    return l


class NetStrength(App):
    title = "AYIS Net Strength"

    def build(self):
        Window.clearcolor = (0.02, 0.03, 0.09, 1)
        self.samples = deque(maxlen=30)   # last 30 seconds
        self.web, self.speed = None, None
        self.running, self.speed_on = True, True
        root = BoxLayout(orientation="vertical", padding=dp(16), spacing=dp(8))
        root.add_widget(mk("MADE BY ISLAM ABDULLAHI", 13, (1, 0.85, 0.4, 1), True, 0.04))
        root.add_widget(mk("AYIS", 38, (0.4, 0.95, 1, 1), True, 0.08))
        root.add_widget(mk("NET STRENGTH  //  LIVE SCAN", 13, (0.55, 0.7, 1, 1), False, 0.04))
        self.bars = Bars(size_hint_y=0.2)
        root.add_widget(self.bars)
        self.verdict = mk("Measuring...", 30, (1, 1, 1, 1), True, 0.1)
        root.add_widget(self.verdict)
        self.why = mk("", 15, (1, 0.85, 0.4, 1), False, 0.06)
        root.add_widget(self.why)
        self.graph = Graph(size_hint_y=0.2)
        root.add_widget(self.graph)
        self.stats = mk("", 17, (0.85, 0.9, 1, 1), False, 0.26)
        root.add_widget(self.stats)
        row = BoxLayout(size_hint_y=0.09, spacing=dp(8))
        self.b1 = Button(text="Pause", background_normal="", background_color=(0.4, 0.2, 0.2, 1))
        self.b2 = Button(text="Speed checks: ON", background_normal="", background_color=(0.15, 0.22, 0.5, 1))
        self.b1.bind(on_release=self.toggle_run)
        self.b2.bind(on_release=self.toggle_speed)
        self.b3 = Button(text="FX: ON", background_normal="", background_color=(0.1, 0.15, 0.35, 1))
        self.b3.bind(on_release=self.toggle_fx)
        row.add_widget(self.b1)
        row.add_widget(self.b2)
        row.add_widget(self.b3)
        root.add_widget(row)
        threading.Thread(target=self.loop, daemon=True).start()
        shell = FloatLayout()
        self.rain = Rain()
        shell.add_widget(self.rain)
        shell.add_widget(root)
        return shell

    def toggle_run(self, *a):
        self.running = not self.running
        self.b1.text = "Pause" if self.running else "Resume"

    def toggle_speed(self, *a):
        self.speed_on = not self.speed_on
        self.speed = None if not self.speed_on else self.speed
        self.b2.text = "Speed checks: " + ("ON" if self.speed_on else "OFF")

    def toggle_fx(self, *a):
        self.rain.paused = not self.rain.paused
        self.rain.opacity = 0 if self.rain.paused else 1
        self.b3.text = "FX: " + ("OFF" if self.rain.paused else "ON")

    def loop(self):
        n = 0
        while True:
            if self.running:
                n += 1
                self.samples.append(tcp_ping())
                if n % 3 == 1:
                    self.web = http_time()
                if self.speed_on and n % 15 == 5:
                    self.speed = speed_sample()
                Clock.schedule_once(self.refresh)
            time.sleep(1)

    def refresh(self, dt):
        data = list(self.samples)
        self.graph.set(data)
        if len(data) < 3:
            return
        med, p90, jit, loss = summary(data)
        lv, reason = rate(med, p90, loss, self.web, self.speed if self.speed_on else None)
        self.bars.set(lv)
        self.verdict.text = NAMES[lv]
        self.verdict.color = COLORS[lv] + (1,)
        self.why.text = "Limited by: " + reason if lv < 5 else "All checks look healthy"
        page = "n/a" if self.web is None else ("failed" if self.web < 0 else "%d ms" % self.web)
        spd = "off" if not self.speed_on else ("measuring..." if self.speed is None else ("failed" if self.speed <= 0 else "%.1f Mbps" % self.speed))
        self.stats.text = "Ping: %s   Jitter: %s\nPacket loss: %d%%   Page load: %s\nSpeed (approx): %s" % (
            "--" if med is None else "%d ms" % med, "--" if jit is None else "%d ms" % jit, loss, page, spd)


if __name__ == "__main__":
    NetStrength().run()
