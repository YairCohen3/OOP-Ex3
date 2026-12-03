"""Tkinter window that plays back a Replay. All logic lives in gui/replay.py."""
import tkinter as tk

from algorithm.elevator_spec import expand_floors

SPEEDS = [1, 2, 5, 10, 30, 60]
FPS = 30
COLORS = {"open": "#2e9e5b", "stopped": "#8fd1a8", "moving": "#2f6fd6", "idle": "#8a8f98", "skip": "#eceef1",
          "waiting": "#c0392b", "riding": "#2f6fd6"}
PANEL_W = 300  # width of the request-queue panel


class ReplayViewer:
    def __init__(self, config, replay, speed=10):
        self.replay = replay
        self.floors = sorted(expand_floors(config["building"]["floors"]))
        self.served = {e["id"]: expand_floors(e["floors"]) for e in config["building"]["elevators"]}
        self.t, self.playing = 0.0, False

        self.root = tk.Tk()
        self.root.title("Elevator replay – %s" % config["building"]["name"])
        self.row_h = max(14, min(30, 640 // len(self.floors)))
        self.label_w, self.wait_w, self.shaft_w = 50, 70, 90
        self.top = 48                                   # room for elevator names and their queues
        self.panel_x = self.label_w + self.wait_w + self.shaft_w * len(replay.order) + 24
        width = self.panel_x + PANEL_W
        height = max(self.row_h * len(self.floors) + self.top + 10, 420)
        self.canvas = tk.Canvas(self.root, width=width, height=height, bg="white")
        self.canvas.pack(fill="both", expand=True)

        bar = tk.Frame(self.root)
        bar.pack(fill="x", padx=8, pady=6)
        self.play_btn = tk.Button(bar, text="▶ Play", width=8, command=self.toggle)
        self.play_btn.pack(side="left")
        self.speed = tk.IntVar(value=speed)
        tk.OptionMenu(bar, self.speed, *SPEEDS).pack(side="left", padx=6)
        tk.Label(bar, text="× speed").pack(side="left")
        self.slider = tk.Scale(bar, from_=0, to=replay.duration, orient="horizontal",
                               resolution=0.1, showvalue=False, command=self.seek, length=300)
        self.slider.pack(side="left", fill="x", expand=True, padx=8)
        self.status = tk.Label(bar, width=42, anchor="w", font=("TkFixedFont", 10))
        self.status.pack(side="left")
        self.draw()

    # --- controls ------------------------------------------------------------------------------

    def toggle(self):
        self.playing = not self.playing
        self.play_btn.config(text="⏸ Pause" if self.playing else "▶ Play")
        if self.playing:
            self.tick()

    def seek(self, value):
        self.t = float(value)
        self.draw()

    def tick(self):
        if not self.playing:
            return
        self.t = min(self.t + self.speed.get() / FPS, self.replay.duration)
        self.slider.set(self.t)
        self.draw()
        if self.t >= self.replay.duration:
            self.toggle()
            return
        self.root.after(1000 // FPS, self.tick)

    # --- drawing -------------------------------------------------------------------------------

    def y(self, floor):
        """Canvas y of the bottom of a floor (top floor drawn at the top)."""
        return self.top + (self.floors[-1] - floor + 1) * self.row_h

    def draw(self):
        c, r, t = self.canvas, self.replay, self.t
        c.delete("all")
        waiting = r.waiting_at(t)
        x0 = self.label_w + self.wait_w
        for i, eid in enumerate(r.order):
            cx = x0 + i * self.shaft_w + self.shaft_w / 2
            c.create_text(cx, 14, text=eid, font=("TkDefaultFont", 11, "bold"))
            queue = r.queue_at(eid, t)
            text = "→ " + " ".join(str(f) for f in queue[:3]) + (" …" if len(queue) > 3 else "") if queue else "idle"
            c.create_text(cx, 32, text=text, fill="#555b66", font=("TkDefaultFont", 9))
        for f in self.floors:
            y = self.y(f)
            c.create_line(0, y, x0 + self.shaft_w * len(r.order), y, fill="#d0d4da")
            c.create_text(self.label_w - 8, y - self.row_h / 2, text=str(f), anchor="e")
            if waiting.get(f):
                c.create_text(self.label_w + 8, y - self.row_h / 2, anchor="w", fill="#c0392b",
                              text="●" * min(waiting[f], 5) + (" %d" % waiting[f] if waiting[f] > 5 else ""))
            for i, eid in enumerate(r.order):
                if f not in self.served[eid]:   # floors this elevator skips
                    xs = x0 + i * self.shaft_w
                    c.create_rectangle(xs + 6, y - self.row_h, xs + self.shaft_w - 6, y,
                                       fill=COLORS["skip"], outline="")
        for i, eid in enumerate(r.order):
            pos, doors, inside = r.elevator_at(eid, t)
            moving = abs(pos - round(pos)) > 1e-6
            if doors:
                color = COLORS["open"]
            elif moving:
                color = COLORS["moving"]
            elif r.queue_at(eid, t):
                color = COLORS["stopped"]     # at a stop, doors opening or closing
            else:
                color = COLORS["idle"]
            xs, ybot = x0 + i * self.shaft_w, self.y(pos)
            c.create_rectangle(xs + 12, ybot - self.row_h + 2, xs + self.shaft_w - 12, ybot - 1,
                               fill=color, outline="")
            c.create_text(xs + self.shaft_w / 2, ybot - self.row_h / 2, text=str(inside), fill="white",
                          font=("TkDefaultFont", 10, "bold"))
        self.draw_requests(r.active_requests(t))
        total = len(r.passengers)
        self.status.config(text="t = %7.1f s   delivered %d/%d   waiting %d"
                                % (t, r.delivered_at(t), total, sum(waiting.values())))

    def draw_requests(self, active):
        """Right-hand panel: every request that has been made and not yet completed."""
        c, x = self.canvas, self.panel_x
        c.create_text(x, 14, anchor="w", text="Request queue (%d active)" % len(active),
                      font=("TkDefaultFont", 11, "bold"))
        c.create_text(x, 34, anchor="w", fill="#555b66", font=("TkFixedFont", 9),
                      text="%-7s %-9s %-4s %-8s %s" % ("id", "trip", "car", "status", "age"))
        line_h = 16
        rows_fit = (int(c.cget("height")) - 60) // line_h
        for k, q in enumerate(active[:rows_fit]):
            text = "%-7s %-9s %-4s %-8s %4.0fs" % (q["id"], "%d→%d" % (q["src"], q["dst"]),
                                                  q["elevator_id"], q["status"], q["since"])
            c.create_text(x, 54 + k * line_h, anchor="w", text=text, fill=COLORS[q["status"]],
                          font=("TkFixedFont", 9))
        if len(active) > rows_fit:
            c.create_text(x, 54 + rows_fit * line_h, anchor="w", fill="#555b66",
                          text="+ %d more" % (len(active) - rows_fit), font=("TkFixedFont", 9))

    def run(self):
        self.root.mainloop()
