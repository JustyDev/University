# -*- coding: utf-8 -*-
"""Учебная система проектирования производственных участков обувного предприятия.

Python 3.10+, стандартная библиотека (tkinter, json, csv, math).
"""
from __future__ import annotations

import csv
import copy
import json
import math
import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from datetime import datetime

APP_TITLE = "Проектировщик производственных участков"
APP_VERSION = "1.0"

PALETTE = [
    {"kind": "Склад материалов", "name": "Склад материалов", "w": 6.0, "h": 4.5, "workers": 2, "capacity": 0, "category": "Склад", "obstacle": False, "color": "#DCEAF7", "note": "Приём и временное хранение материалов"},
    {"kind": "Раскрой", "name": "Раскройный участок", "w": 6.0, "h": 4.5, "workers": 4, "capacity": 160, "category": "Производство", "obstacle": False, "color": "#FCE5CD", "note": "Подготовка и раскрой деталей верха"},
    {"kind": "Швейный участок", "name": "Швейный участок", "w": 7.0, "h": 5.0, "workers": 8, "capacity": 120, "category": "Производство", "obstacle": False, "color": "#F4CCCC", "note": "Сборка заготовки верха обуви"},
    {"kind": "Затяжка", "name": "Участок затяжки", "w": 6.0, "h": 4.5, "workers": 5, "capacity": 95, "category": "Производство", "obstacle": False, "color": "#D9EAD3", "note": "Формование заготовки на колодке"},
    {"kind": "Крепление подошвы", "name": "Крепление подошвы", "w": 5.5, "h": 4.0, "workers": 4, "capacity": 90, "category": "Производство", "obstacle": False, "color": "#D0E0E3", "note": "Соединение низа и верха обуви"},
    {"kind": "Отделка", "name": "Отделочный участок", "w": 5.0, "h": 4.0, "workers": 4, "capacity": 85, "category": "Производство", "obstacle": False, "color": "#EADCF8", "note": "Зачистка, очистка и финишная обработка"},
    {"kind": "Контроль качества", "name": "Контроль качества", "w": 4.5, "h": 3.5, "workers": 3, "capacity": 100, "category": "Контроль", "obstacle": False, "color": "#FFF2CC", "note": "Визуальный и измерительный контроль"},
    {"kind": "Упаковка", "name": "Упаковочный участок", "w": 5.0, "h": 3.5, "workers": 3, "capacity": 100, "category": "Производство", "obstacle": False, "color": "#D9D2E9", "note": "Маркировка и упаковка готовой продукции"},
    {"kind": "Склад готовой продукции", "name": "Склад готовой продукции", "w": 6.0, "h": 4.5, "workers": 2, "capacity": 0, "category": "Склад", "obstacle": False, "color": "#CFE2F3", "note": "Накопление партий перед отгрузкой"},
    {"kind": "Экспедиция", "name": "Экспедиция / отгрузка", "w": 5.0, "h": 3.0, "workers": 2, "capacity": 0, "category": "Логистика", "obstacle": False, "color": "#FCE5CD", "note": "Подготовка и передача продукции перевозчику"},
    {"kind": "Колонна", "name": "Колонна здания", "w": 0.8, "h": 0.8, "workers": 0, "capacity": 0, "category": "Ограничение", "obstacle": True, "color": "#999999", "note": "Неперемещаемая конструктивная колонна"},
    {"kind": "Проход", "name": "Зона прохода", "w": 2.0, "h": 5.0, "workers": 0, "capacity": 0, "category": "Ограничение", "obstacle": True, "color": "#B7B7B7", "note": "Зона, которую нельзя занимать оборудованием"},
]


def make_demo_project():
    equipment = []
    placements = [
        ("EQ01", 1, 1, 6, 4.5), ("EQ02", 9, 1, 6, 4.5), ("EQ03", 17, 1, 7, 5),
        ("EQ04", 26, 1, 6, 4.5), ("EQ05", 26, 10, 5.5, 4), ("EQ06", 18, 11, 5, 4),
        ("EQ07", 10, 11, 4.5, 3.5), ("EQ08", 2, 12, 5, 3.5), ("EQ09", 10, 20, 6, 4.5),
        ("EQ10", 20, 20, 5, 3), ("EQ11", 34, 5, 0.8, 0.8),
    ]
    lookup = {p["kind"]: p for p in PALETTE}
    kinds = ["Склад материалов", "Раскрой", "Швейный участок", "Затяжка", "Крепление подошвы", "Отделка", "Контроль качества", "Упаковка", "Склад готовой продукции", "Экспедиция", "Колонна"]
    for i, (code, x, y, w, h) in enumerate(placements):
        p = copy.deepcopy(lookup[kinds[i]])
        p.update({"id": code, "x": x, "y": y, "w": w, "h": h})
        equipment.append(p)
    flows = [
        {"id": "F01", "source": "EQ01", "target": "EQ02", "product": "Материалы для раскроя", "loads": 42},
        {"id": "F02", "source": "EQ02", "target": "EQ03", "product": "Детали кроя", "loads": 40},
        {"id": "F03", "source": "EQ03", "target": "EQ04", "product": "Заготовки верха", "loads": 38},
        {"id": "F04", "source": "EQ04", "target": "EQ05", "product": "Полуфабрикаты", "loads": 36},
        {"id": "F05", "source": "EQ05", "target": "EQ06", "product": "Обувь после крепления низа", "loads": 35},
        {"id": "F06", "source": "EQ06", "target": "EQ07", "product": "Обувь на контроль", "loads": 35},
        {"id": "F07", "source": "EQ07", "target": "EQ08", "product": "Годная продукция", "loads": 33},
        {"id": "F08", "source": "EQ08", "target": "EQ09", "product": "Упакованная обувь", "loads": 33},
        {"id": "F09", "source": "EQ09", "target": "EQ10", "product": "Партии к отгрузке", "loads": 30},
        {"id": "F10", "source": "EQ03", "target": "EQ07", "product": "Партия на промежуточный контроль", "loads": 5},
    ]
    return {"project_name": "Учебный обувной цех - базовый вариант", "room": {"width": 36.0, "height": 26.0},
            "equipment": equipment, "flows": flows, "cost_per_load_m": 0.12, "scenarios": []}


def center(obj):
    return (float(obj["x"]) + float(obj["w"]) / 2, float(obj["y"]) + float(obj["h"]) / 2)


def flow_distance(a, b):
    """Оценка прямоугольного (ортогонального) расстояния между центрами объектов."""
    ax, ay = center(a); bx, by = center(b)
    return abs(ax - bx) + abs(ay - by)


def analyze(project):
    room = project["room"]
    items = project["equipment"]
    flows = project["flows"]
    by_id = {x["id"]: x for x in items}
    warnings = []
    overlaps = []
    for item in items:
        x, y, w, h = map(float, (item["x"], item["y"], item["w"], item["h"]))
        if x < 0 or y < 0 or x + w > room["width"] or y + h > room["height"]:
            warnings.append(f"{item['name']}: объект выходит за границы помещения.")
    for i, a in enumerate(items):
        for b in items[i + 1:]:
            ax1, ay1, ax2, ay2 = a["x"], a["y"], a["x"] + a["w"], a["y"] + a["h"]
            bx1, by1, bx2, by2 = b["x"], b["y"], b["x"] + b["w"], b["y"] + b["h"]
            if min(ax2, bx2) - max(ax1, bx1) > 1e-8 and min(ay2, by2) - max(ay1, by1) > 1e-8:
                overlaps.append((a["name"], b["name"]))
                warnings.append(f"Пересечение: {a['name']} / {b['name']}.")
    incoming = {x["id"]: 0.0 for x in items}
    outgoing = {x["id"]: 0.0 for x in items}
    flow_rows = []
    total_load_m = 0.0
    for f in flows:
        if f["source"] not in by_id or f["target"] not in by_id:
            warnings.append(f"Поток {f['id']}: не найден объект-источник или объект-получатель.")
            continue
        d = flow_distance(by_id[f["source"]], by_id[f["target"]])
        work = d * float(f["loads"])
        total_load_m += work
        outgoing[f["source"]] += float(f["loads"])
        incoming[f["target"]] += float(f["loads"])
        flow_rows.append({**f, "distance": d, "work": work})
    workcenters = []
    max_util = 0.0
    for item in items:
        cap = float(item.get("capacity", 0) or 0)
        if item.get("category") in ("Производство", "Контроль") and cap > 0:
            load = max(incoming[item["id"]], outgoing[item["id"]])
            util = load / cap * 100
            max_util = max(max_util, util)
            status = "Перегрузка" if util > 100 else ("Высокая загрузка" if util >= 85 else "Резерв мощности")
            workcenters.append({"name": item["name"], "load": load, "capacity": cap, "util": util, "status": status})
    area = sum(float(x["w"]) * float(x["h"]) for x in items)
    room_area = float(room["width"]) * float(room["height"])
    transport_cost = total_load_m * float(project.get("cost_per_load_m", 0.12))
    flow_rows.sort(key=lambda x: x["work"], reverse=True)
    workcenters.sort(key=lambda x: x["util"], reverse=True)
    return {"warnings": warnings, "overlaps": overlaps, "flow_rows": flow_rows, "workcenters": workcenters,
            "room_area": room_area, "equipment_area": area, "area_ratio": area / room_area * 100 if room_area else 0,
            "total_flow": sum(float(f["loads"]) for f in flows), "transport_work": total_load_m,
            "transport_cost": transport_cost, "max_util": max_util, "incoming": incoming, "outgoing": outgoing}


class ProductionLayoutApp:
    def __init__(self, root):
        self.root = root
        self.root.title(f"{APP_TITLE} v{APP_VERSION}")
        self.root.geometry("1360x900")
        self.root.minsize(1120, 760)
        self.project = make_demo_project()
        self.selected_id = None
        self.active_tool = None
        self.drag_offset = (0.0, 0.0)
        self.dragging = False
        self.scale = 20.0
        self.show_grid = True
        self.show_flows = True
        self.show_ids = False
        self.current_file = None
        self.scenarios = [{"name": "Исходная планировка", "state": copy.deepcopy(self.project)}]
        self._build_ui()
        self.refresh_all()
        self.root.bind("<Delete>", lambda e: self.delete_selected())
        self.root.bind("<Key-r>", lambda e: self.rotate_selected())
        self.root.bind("<Control-s>", lambda e: self.save_project())
        self.root.bind("<Control-o>", lambda e: self.open_project())

    def _build_ui(self):
        top = ttk.Frame(self.root, padding=(10, 7))
        top.pack(fill="x")
        ttk.Label(top, text="ПРОЕКТИРОВЩИК ПРОИЗВОДСТВЕННЫХ УЧАСТКОВ", font=("Segoe UI", 14, "bold")).pack(side="left")
        menu = ttk.Frame(top); menu.pack(side="right")
        for text, cmd in [("Новый", self.new_project), ("Открыть", self.open_project), ("Сохранить", self.save_project), ("SVG", self.export_svg), ("CSV", self.export_csv)]:
            ttk.Button(menu, text=text, command=cmd).pack(side="left", padx=3)

        self.project_label = ttk.Label(self.root, text="", padding=(10, 0), foreground="#4A5968")
        self.project_label.pack(fill="x")
        self.nb = ttk.Notebook(self.root); self.nb.pack(fill="both", expand=True, padx=8, pady=8)
        self.layout_tab = ttk.Frame(self.nb); self.flow_tab = ttk.Frame(self.nb); self.equip_tab = ttk.Frame(self.nb)
        self.analysis_tab = ttk.Frame(self.nb); self.scenario_tab = ttk.Frame(self.nb)
        self.nb.add(self.layout_tab, text="Планировка")
        self.nb.add(self.flow_tab, text="Материальные потоки")
        self.nb.add(self.equip_tab, text="Оборудование")
        self.nb.add(self.analysis_tab, text="Анализ участка")
        self.nb.add(self.scenario_tab, text="Варианты планировки")
        self._build_layout_tab(); self._build_flow_tab(); self._build_equip_tab(); self._build_analysis_tab(); self._build_scenario_tab()
        self.status = tk.StringVar(value="Готово. Выберите элемент библиотеки и щёлкните по плану, чтобы разместить его.")
        ttk.Label(self.root, textvariable=self.status, relief="sunken", anchor="w", padding=5).pack(fill="x", side="bottom")

    def _build_layout_tab(self):
        outer = ttk.Panedwindow(self.layout_tab, orient="horizontal"); outer.pack(fill="both", expand=True, padx=6, pady=6)
        left = ttk.Frame(outer, width=190); center_frame = ttk.Frame(outer); right = ttk.Frame(outer, width=245)
        outer.add(left, weight=0); outer.add(center_frame, weight=1); outer.add(right, weight=0)
        ttk.Label(left, text="БИБЛИОТЕКА ОБЪЕКТОВ", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(2, 8))
        ttk.Label(left, text="Выберите объект, затем укажите его положение на плане.", wraplength=185).pack(anchor="w", pady=(0, 8))
        for p in PALETTE:
            title = f"{p['kind']}  ({p['w']:g}×{p['h']:g} м)"
            ttk.Button(left, text=title, command=lambda data=p: self.set_tool(data)).pack(fill="x", pady=2)
        ttk.Separator(left).pack(fill="x", pady=8)
        self.tool_label = ttk.Label(left, text="Режим: выбор объекта", foreground="#245A85", wraplength=190)
        self.tool_label.pack(anchor="w", pady=3)
        ttk.Button(left, text="Отменить размещение", command=self.cancel_tool).pack(fill="x", pady=2)
        ttk.Button(left, text="Удалить выбранный (Del)", command=self.delete_selected).pack(fill="x", pady=2)
        ttk.Button(left, text="Повернуть 90° (R)", command=self.rotate_selected).pack(fill="x", pady=2)
        ttk.Button(left, text="Дублировать", command=self.duplicate_selected).pack(fill="x", pady=2)
        ttk.Separator(left).pack(fill="x", pady=8)
        self.grid_var = tk.BooleanVar(value=True); self.flow_var = tk.BooleanVar(value=True); self.id_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(left, text="Показывать сетку", variable=self.grid_var, command=self.refresh_canvas).pack(anchor="w")
        ttk.Checkbutton(left, text="Показывать потоки", variable=self.flow_var, command=self.refresh_canvas).pack(anchor="w")
        ttk.Checkbutton(left, text="Показывать коды объектов", variable=self.id_var, command=self.refresh_canvas).pack(anchor="w")
        ttk.Label(left, text="Масштаб плана").pack(anchor="w", pady=(8, 0))
        self.zoom_var = tk.IntVar(value=20)
        ttk.Scale(left, from_=12, to=30, variable=self.zoom_var, command=self.on_zoom).pack(fill="x")

        roombar = ttk.Frame(center_frame); roombar.pack(fill="x", pady=(0, 4))
        ttk.Label(roombar, text="Помещение, м: ширина").pack(side="left")
        self.room_w_var = tk.StringVar(value=str(self.project["room"]["width"]))
        self.room_h_var = tk.StringVar(value=str(self.project["room"]["height"]))
        ttk.Entry(roombar, textvariable=self.room_w_var, width=6).pack(side="left", padx=3)
        ttk.Label(roombar, text="высота").pack(side="left")
        ttk.Entry(roombar, textvariable=self.room_h_var, width=6).pack(side="left", padx=3)
        ttk.Button(roombar, text="Изменить помещение", command=self.change_room).pack(side="left", padx=5)
        canvas_holder = ttk.Frame(center_frame); canvas_holder.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(canvas_holder, background="#FAFBFC", highlightthickness=1, highlightbackground="#AAB3BC", xscrollincrement=20, yscrollincrement=20)
        xbar = ttk.Scrollbar(canvas_holder, orient="horizontal", command=self.canvas.xview)
        ybar = ttk.Scrollbar(canvas_holder, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(xscrollcommand=xbar.set, yscrollcommand=ybar.set)
        self.canvas.grid(row=0, column=0, sticky="nsew"); ybar.grid(row=0, column=1, sticky="ns"); xbar.grid(row=1, column=0, sticky="ew")
        canvas_holder.rowconfigure(0, weight=1); canvas_holder.columnconfigure(0, weight=1)
        self.canvas.bind("<Button-1>", self.canvas_click)
        self.canvas.bind("<B1-Motion>", self.canvas_drag)
        self.canvas.bind("<ButtonRelease-1>", self.canvas_release)
        self.canvas.bind("<Configure>", lambda e: self.refresh_canvas())

        ttk.Label(right, text="СВОЙСТВА ОБЪЕКТА", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(2, 8))
        self.prop_vars = {k: tk.StringVar() for k in ("name", "x", "y", "w", "h", "workers", "capacity", "category")}
        labels = [("Название", "name"), ("X, м", "x"), ("Y, м", "y"), ("Ширина, м", "w"), ("Высота, м", "h"), ("Работники", "workers"), ("Мощность, ед./смену", "capacity"), ("Категория", "category")]
        for label, key in labels:
            row = ttk.Frame(right); row.pack(fill="x", pady=3)
            ttk.Label(row, text=label, width=16).pack(side="left")
            ttk.Entry(row, textvariable=self.prop_vars[key], width=10).pack(side="right", fill="x", expand=True)
        ttk.Button(right, text="Применить свойства", command=self.apply_properties).pack(fill="x", pady=7)
        self.selected_info = tk.Text(right, height=10, width=30, wrap="word", state="disabled")
        self.selected_info.pack(fill="both", expand=True, pady=5)

    def _build_flow_tab(self):
        frame = ttk.Frame(self.flow_tab, padding=10); frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Материальные потоки между участками", font=("Segoe UI", 12, "bold")).pack(anchor="w")
        ttk.Label(frame, text="Интенсивность задаётся в условных грузовых перемещениях за смену. Расстояние рассчитывается по прямоугольной метрике между центрами объектов.", wraplength=1150).pack(anchor="w", pady=(2, 8))
        form = ttk.LabelFrame(frame, text="Добавить или изменить поток", padding=8); form.pack(fill="x", pady=5)
        self.flow_source = tk.StringVar(); self.flow_target = tk.StringVar(); self.flow_product = tk.StringVar(value="Полуфабрикат"); self.flow_loads = tk.StringVar(value="20")
        ttk.Label(form, text="Откуда").grid(row=0, column=0, sticky="w", padx=3)
        self.flow_source_cb = ttk.Combobox(form, textvariable=self.flow_source, width=28, state="readonly"); self.flow_source_cb.grid(row=0, column=1, padx=3)
        ttk.Label(form, text="Куда").grid(row=0, column=2, sticky="w", padx=3)
        self.flow_target_cb = ttk.Combobox(form, textvariable=self.flow_target, width=28, state="readonly"); self.flow_target_cb.grid(row=0, column=3, padx=3)
        ttk.Label(form, text="Наименование потока").grid(row=1, column=0, sticky="w", padx=3, pady=5)
        ttk.Entry(form, textvariable=self.flow_product, width=31).grid(row=1, column=1, padx=3, sticky="w")
        ttk.Label(form, text="Перемещений за смену").grid(row=1, column=2, sticky="w", padx=3)
        ttk.Entry(form, textvariable=self.flow_loads, width=12).grid(row=1, column=3, padx=3, sticky="w")
        buttons = ttk.Frame(form); buttons.grid(row=0, column=4, rowspan=2, padx=10)
        ttk.Button(buttons, text="Добавить поток", command=self.add_flow).pack(fill="x", pady=2)
        ttk.Button(buttons, text="Изменить выбранный", command=self.update_flow).pack(fill="x", pady=2)
        ttk.Button(buttons, text="Удалить выбранный", command=self.delete_flow).pack(fill="x", pady=2)
        cols = ("id", "source", "target", "product", "loads", "distance", "work")
        self.flow_tree = ttk.Treeview(frame, columns=cols, show="headings", height=18)
        headers = {"id": "Код", "source": "Откуда", "target": "Куда", "product": "Материальный поток", "loads": "Перем./смену", "distance": "Расстояние, м", "work": "Транспортная работа"}
        widths = {"id": 55, "source": 185, "target": 185, "product": 300, "loads": 100, "distance": 110, "work": 145}
        for c in cols:
            self.flow_tree.heading(c, text=headers[c]); self.flow_tree.column(c, width=widths[c], anchor="w" if c in ("source", "target", "product") else "center")
        self.flow_tree.pack(fill="both", expand=True, pady=7); self.flow_tree.bind("<<TreeviewSelect>>", self.on_flow_select)
        self.flow_summary = ttk.Label(frame, text="", font=("Segoe UI", 10, "bold")); self.flow_summary.pack(anchor="w")

    def _build_equip_tab(self):
        frame = ttk.Frame(self.equip_tab, padding=10); frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Ведомость оборудования и производственных зон", font=("Segoe UI", 12, "bold")).pack(anchor="w")
        cols = ("id", "name", "category", "size", "area", "workers", "capacity", "note")
        self.equip_tree = ttk.Treeview(frame, columns=cols, show="headings", height=20)
        headers = {"id":"Код", "name":"Наименование", "category":"Категория", "size":"Размеры, м", "area":"Площадь, м²", "workers":"Работники", "capacity":"Мощность/смену", "note":"Примечание"}
        widths = {"id":60,"name":210,"category":120,"size":95,"area":100,"workers":85,"capacity":115,"note":360}
        for c in cols:
            self.equip_tree.heading(c, text=headers[c]); self.equip_tree.column(c, width=widths[c], anchor="w" if c in ("name","note","category") else "center")
        self.equip_tree.pack(fill="both", expand=True); self.equip_tree.bind("<<TreeviewSelect>>", self.on_equip_select)
        bar = ttk.Frame(frame); bar.pack(fill="x", pady=7)
        ttk.Button(bar, text="Выбрать на плане", command=self.select_equipment_on_plan).pack(side="left", padx=3)
        ttk.Button(bar, text="Добавить пользовательскую зону", command=self.add_custom_zone).pack(side="left", padx=3)
        ttk.Button(bar, text="Удалить выбранный объект", command=self.delete_equipment_from_table).pack(side="left", padx=3)
        ttk.Label(frame, text="Мощность используется как ориентир для оценки загрузки. Для складов и зон без производственной мощности значение 0.", foreground="#555").pack(anchor="w", pady=3)

    def _build_analysis_tab(self):
        frame = ttk.Frame(self.analysis_tab, padding=10); frame.pack(fill="both", expand=True)
        header = ttk.Frame(frame); header.pack(fill="x")
        ttk.Label(header, text="Анализ компоновки производственного участка", font=("Segoe UI", 12, "bold")).pack(side="left")
        ttk.Button(header, text="Пересчитать показатели", command=self.refresh_analysis).pack(side="right")
        self.kpi_text = tk.Text(frame, height=8, wrap="word", font=("Consolas", 10), background="#F7F9FB")
        self.kpi_text.pack(fill="x", pady=7)
        lower = ttk.Panedwindow(frame, orient="horizontal"); lower.pack(fill="both", expand=True)
        left = ttk.Frame(lower); right = ttk.Frame(lower); lower.add(left, weight=1); lower.add(right, weight=1)
        ttk.Label(left, text="Загрузка рабочих центров", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.capacity_tree = ttk.Treeview(left, columns=("name","load","capacity","util","status"), show="headings", height=12)
        for c, t, w in [("name","Участок",190),("load","Поток",75),("capacity","Мощность",85),("util","Загрузка",85),("status","Оценка",145)]:
            self.capacity_tree.heading(c, text=t); self.capacity_tree.column(c, width=w, anchor="w" if c in ("name","status") else "center")
        self.capacity_tree.pack(fill="both", expand=True, pady=4)
        ttk.Label(right, text="Предупреждения и замечания", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.warning_text = tk.Text(right, height=12, wrap="word", background="#FFF9F2")
        self.warning_text.pack(fill="both", expand=True, pady=4)

    def _build_scenario_tab(self):
        frame = ttk.Frame(self.scenario_tab, padding=10); frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Сравнение альтернативных вариантов планировки", font=("Segoe UI", 12, "bold")).pack(anchor="w")
        ttk.Label(frame, text="Сохраните контрольный вариант, измените размещение оборудования или потоки, затем сравните показатели текущего проекта с сохранённым вариантом.", wraplength=1150).pack(anchor="w", pady=4)
        bar = ttk.Frame(frame); bar.pack(fill="x", pady=7)
        ttk.Button(bar, text="Сохранить текущую планировку как вариант", command=self.save_scenario).pack(side="left", padx=3)
        ttk.Button(bar, text="Сравнить с выбранным", command=self.compare_scenario).pack(side="left", padx=3)
        ttk.Button(bar, text="Загрузить выбранный вариант", command=self.load_scenario).pack(side="left", padx=3)
        ttk.Button(bar, text="Удалить вариант", command=self.delete_scenario).pack(side="left", padx=3)
        body = ttk.Panedwindow(frame, orient="horizontal"); body.pack(fill="both", expand=True)
        left = ttk.Frame(body, width=300); right = ttk.Frame(body); body.add(left, weight=0); body.add(right, weight=1)
        ttk.Label(left, text="Сохранённые варианты", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.scenario_list = tk.Listbox(left, height=18); self.scenario_list.pack(fill="both", expand=True, pady=4)
        ttk.Label(right, text="Сравнение показателей", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.scenario_text = tk.Text(right, wrap="word", font=("Consolas", 10), background="#F7F9FB")
        self.scenario_text.pack(fill="both", expand=True, pady=4)

    # ---------- common helpers ----------
    def _set_text(self, widget, text):
        widget.configure(state="normal"); widget.delete("1.0", "end"); widget.insert("1.0", text); widget.configure(state="disabled")

    def _name_map(self):
        return {x["id"]: f"{x['id']} - {x['name']}" for x in self.project["equipment"]}

    def refresh_all(self):
        self.project_label.configure(text=f"Проект: {self.project.get('project_name','Без названия')}    |    Помещение: {self.project['room']['width']:g} × {self.project['room']['height']:g} м    |    Объектов: {len(self.project['equipment'])}    |    Потоков: {len(self.project['flows'])}")
        self.room_w_var.set(str(self.project["room"]["width"])); self.room_h_var.set(str(self.project["room"]["height"]))
        self.refresh_canvas(); self.refresh_flow_tree(); self.refresh_equipment_tree(); self.refresh_analysis(); self.refresh_scenarios(); self.refresh_flow_combos(); self.refresh_properties()

    def refresh_canvas(self):
        if not hasattr(self, "canvas"): return
        c = self.canvas; c.delete("all")
        self.scale = float(self.zoom_var.get()) if hasattr(self, "zoom_var") else 20.0
        room = self.project["room"]; s = self.scale; margin = 35
        width_px = room["width"] * s; height_px = room["height"] * s
        c.configure(scrollregion=(0, 0, width_px + 2*margin, height_px + 2*margin))
        if self.grid_var.get():
            step = s
            for i in range(int(room["width"]) + 1):
                x = margin + i * step
                c.create_line(x, margin, x, margin + height_px, fill="#E6E9ED")
                c.create_text(x, margin - 12, text=str(i), fill="#777", font=("Arial", 7))
            for j in range(int(room["height"]) + 1):
                y = margin + j * step
                c.create_line(margin, y, margin + width_px, y, fill="#E6E9ED")
                c.create_text(margin - 12, y, text=str(j), fill="#777", font=("Arial", 7))
        c.create_rectangle(margin, margin, margin + width_px, margin + height_px, outline="#263746", width=3)
        c.create_text(margin + 8, margin - 23, anchor="w", text=f"План помещения {room['width']:g} × {room['height']:g} м", font=("Arial", 10, "bold"), fill="#263746")
        if self.flow_var.get():
            self._draw_flows(margin, s)
        for item in self.project["equipment"]:
            x1 = margin + item["x"] * s; y1 = margin + item["y"] * s
            x2 = x1 + item["w"] * s; y2 = y1 + item["h"] * s
            selected = item["id"] == self.selected_id
            fill = item.get("color", "#DCE6F1")
            outline = "#D62728" if selected else ("#555555" if item.get("obstacle") else "#38536B")
            c.create_rectangle(x1, y1, x2, y2, fill=fill, outline=outline, width=3 if selected else 1.5)
            if item.get("obstacle"):
                c.create_line(x1, y1, x2, y2, fill="#777", width=2)
                c.create_line(x1, y2, x2, y1, fill="#777", width=2)
            label = item["name"]
            if self.id_var.get(): label = item["id"] + "\n" + label
            c.create_text((x1+x2)/2, (y1+y2)/2, text=label, width=max(45, x2-x1-8), justify="center", font=("Arial", max(7, int(s*0.42)), "bold"), fill="#28333C")
            c.create_text(x1+4, y2-4, anchor="sw", text=f"{item['w']:g}×{item['h']:g} м", fill="#45515A", font=("Arial", 7))
        c.configure(scrollregion=(0, 0, width_px + 2*margin, height_px + 2*margin))

    def _draw_flows(self, margin, scale):
        c = self.canvas; by_id = {x["id"]: x for x in self.project["equipment"]}
        for f in self.project["flows"]:
            if f["source"] not in by_id or f["target"] not in by_id: continue
            ax, ay = center(by_id[f["source"]]); bx, by = center(by_id[f["target"]])
            x1, y1 = margin + ax*scale, margin + ay*scale; x2, y2 = margin + bx*scale, margin + by*scale
            midx = (x1+x2)/2
            c.create_line(x1, y1, midx, y1, midx, y2, x2, y2, fill="#2F75B5", width=max(1, min(5, float(f["loads"])/15)), arrow=tk.LAST, arrowshape=(10, 12, 5), smooth=False)
            c.create_text(midx, (y1+y2)/2, text=str(f["loads"]), fill="#174A70", font=("Arial", 8, "bold"), anchor="center")

    def _canvas_xy(self, event):
        # Учитывает прокрутку Canvas, если пользователь изменял масштаб/область просмотра.
        return self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)

    def canvas_click(self, event):
        px, py = self._canvas_xy(event); margin = 35; s = self.scale
        x = round((px-margin)/s*2)/2; y = round((py-margin)/s*2)/2
        if self.active_tool:
            p = copy.deepcopy(self.active_tool); p["id"] = self.next_equipment_id(); p["x"] = max(0, x); p["y"] = max(0, y)
            self.project["equipment"].append(p); self.selected_id = p["id"]; self.cancel_tool(); self.refresh_all()
            result = analyze(self.project)
            if any(p["id"] in w for w in result["warnings"]): self.status.set("Объект размещён, но есть предупреждения. Проверьте границы и пересечения в разделе анализа.")
            else: self.status.set(f"Размещён объект {p['name']} ({p['id']}).")
            return
        item = self.item_at(px, py)
        self.selected_id = item["id"] if item else None
        if item:
            self.drag_offset = (x - float(item["x"]), y - float(item["y"]))
            self.dragging = True
            self.status.set(f"Выбран {item['name']}. Перетаскивайте объект мышью или меняйте координаты в свойствах.")
        else:
            self.dragging = False; self.status.set("Выбор снят.")
        self.refresh_canvas(); self.refresh_properties(); self.refresh_equipment_tree()

    def canvas_drag(self, event):
        if not self.dragging or not self.selected_id or self.active_tool: return
        px, py = self._canvas_xy(event); margin = 35; s = self.scale
        x = round(((px-margin)/s - self.drag_offset[0])*2)/2
        y = round(((py-margin)/s - self.drag_offset[1])*2)/2
        item = self.find_equipment(self.selected_id)
        if item:
            item["x"] = x; item["y"] = y; self.refresh_canvas(); self.refresh_properties()

    def canvas_release(self, event):
        if self.dragging:
            self.dragging = False; self.refresh_all(); self.status.set("Положение объекта обновлено. Проверьте предупреждения в разделе анализа.")

    def item_at(self, x, y):
        margin = 35; s = self.scale
        mx, my = (x-margin)/s, (y-margin)/s
        for item in reversed(self.project["equipment"]):
            if item["x"] <= mx <= item["x"]+item["w"] and item["y"] <= my <= item["y"]+item["h"]:
                return item
        return None

    def set_tool(self, data):
        self.active_tool = copy.deepcopy(data); self.tool_label.configure(text=f"Режим размещения: {data['kind']} ({data['w']:g}×{data['h']:g} м)")
        self.status.set("Щёлкните по плану в точке размещения верхнего левого угла объекта.")

    def cancel_tool(self):
        self.active_tool = None
        if hasattr(self, "tool_label"): self.tool_label.configure(text="Режим: выбор объекта")

    def on_zoom(self, value):
        self.refresh_canvas()

    def next_equipment_id(self):
        nums = [int(x["id"][2:]) for x in self.project["equipment"] if x["id"].startswith("EQ") and x["id"][2:].isdigit()]
        return f"EQ{(max(nums or [0])+1):02d}"

    def next_flow_id(self):
        nums = [int(x["id"][1:]) for x in self.project["flows"] if x["id"].startswith("F") and x["id"][1:].isdigit()]
        return f"F{(max(nums or [0])+1):02d}"

    def find_equipment(self, item_id):
        return next((x for x in self.project["equipment"] if x["id"] == item_id), None)

    def refresh_properties(self):
        item = self.find_equipment(self.selected_id) if self.selected_id else None
        for k, var in self.prop_vars.items(): var.set(str(item.get(k, "")) if item else "")
        if hasattr(self, "selected_info"):
            text = "Объект не выбран." if not item else (
                f"Код: {item['id']}\nТип: {item['kind']}\nКатегория: {item['category']}\nПлощадь: {item['w']*item['h']:.2f} м²\n"
                f"Персонал: {item['workers']} чел.\nМощность: {item['capacity']} ед./смену\n\n{item.get('note','')}")
            self._set_text(self.selected_info, text)

    def apply_properties(self):
        item = self.find_equipment(self.selected_id) if self.selected_id else None
        if not item: messagebox.showinfo("Свойства", "Сначала выберите объект на плане."); return
        try:
            item["name"] = self.prop_vars["name"].get().strip() or item["name"]
            for key in ("x", "y", "w", "h"):
                item[key] = float(self.prop_vars[key].get().replace(",", "."))
            item["workers"] = int(self.prop_vars["workers"].get())
            item["capacity"] = float(self.prop_vars["capacity"].get().replace(",", "."))
            item["category"] = self.prop_vars["category"].get().strip() or item["category"]
            if item["x"] < 0 or item["y"] < 0 or item["w"] <= 0 or item["h"] <= 0 or item["workers"] < 0 or item["capacity"] < 0:
                raise ValueError("Размеры должны быть положительными, координаты и ресурсы - неотрицательными.")
        except Exception as exc:
            messagebox.showerror("Некорректные свойства", str(exc)); return
        self.refresh_all(); self.status.set("Свойства объекта обновлены.")

    def delete_selected(self):
        if not self.selected_id: return
        item = self.find_equipment(self.selected_id)
        if not item: return
        if not messagebox.askyesno("Удаление", f"Удалить объект «{item['name']}» и связанные с ним материальные потоки?"): return
        iid = self.selected_id
        self.project["equipment"] = [x for x in self.project["equipment"] if x["id"] != iid]
        self.project["flows"] = [f for f in self.project["flows"] if f["source"] != iid and f["target"] != iid]
        self.selected_id = None; self.refresh_all(); self.status.set("Объект и связанные потоки удалены.")

    def rotate_selected(self):
        item = self.find_equipment(self.selected_id) if self.selected_id else None
        if not item: return
        item["w"], item["h"] = item["h"], item["w"]
        self.refresh_all(); self.status.set(f"Объект {item['name']} повернут на 90°.")

    def duplicate_selected(self):
        item = self.find_equipment(self.selected_id) if self.selected_id else None
        if not item: return
        new = copy.deepcopy(item); new["id"] = self.next_equipment_id(); new["name"] += " (копия)"; new["x"] += 1; new["y"] += 1
        self.project["equipment"].append(new); self.selected_id = new["id"]; self.refresh_all()

    def change_room(self):
        try:
            w = float(self.room_w_var.get().replace(",", ".")); h = float(self.room_h_var.get().replace(",", "."))
            if w <= 0 or h <= 0 or w > 200 or h > 200: raise ValueError("Размеры помещения должны быть от 0 до 200 м.")
        except Exception as exc:
            messagebox.showerror("Размер помещения", str(exc)); return
        self.project["room"] = {"width": w, "height": h}; self.refresh_all(); self.status.set("Размер помещения изменён. Проверьте объекты, вышедшие за новые границы.")

    # ---------- flows ----------
    def refresh_flow_combos(self):
        if not hasattr(self, "flow_source_cb"): return
        values = [f"{x['id']} - {x['name']}" for x in self.project["equipment"]]
        self.flow_source_cb["values"] = values; self.flow_target_cb["values"] = values
        if values:
            if self.flow_source.get() not in values: self.flow_source.set(values[0])
            if self.flow_target.get() not in values: self.flow_target.set(values[1] if len(values) > 1 else values[0])

    def _selected_flow_ids(self):
        def parse(v): return v.split(" - ", 1)[0] if " - " in v else ""
        return parse(self.flow_source.get()), parse(self.flow_target.get())

    def add_flow(self):
        src, dst = self._selected_flow_ids()
        try:
            loads = float(self.flow_loads.get().replace(",", "."))
            if not src or not dst or src == dst: raise ValueError("Источник и получатель должны быть разными объектами.")
            if loads <= 0: raise ValueError("Интенсивность должна быть больше нуля.")
            product = self.flow_product.get().strip() or "Материальный поток"
        except Exception as exc: messagebox.showerror("Поток", str(exc)); return
        self.project["flows"].append({"id": self.next_flow_id(), "source": src, "target": dst, "product": product, "loads": loads})
        self.refresh_all(); self.status.set("Материальный поток добавлен.")

    def on_flow_select(self, event=None):
        sel = self.flow_tree.selection()
        if not sel: return
        iid = sel[0]
        f = next((x for x in self.project["flows"] if x["id"] == iid), None)
        if not f: return
        names = self._name_map()
        self.flow_source.set(names.get(f["source"], "")); self.flow_target.set(names.get(f["target"], ""))
        self.flow_product.set(f["product"]); self.flow_loads.set(str(f["loads"]))

    def update_flow(self):
        sel = self.flow_tree.selection()
        if not sel: messagebox.showinfo("Поток", "Выберите строку потока."); return
        f = next((x for x in self.project["flows"] if x["id"] == sel[0]), None)
        if not f: return
        src, dst = self._selected_flow_ids()
        try:
            loads = float(self.flow_loads.get().replace(",", "."))
            if src == dst or loads <= 0: raise ValueError("Укажите разные объекты и положительную интенсивность.")
        except Exception as exc: messagebox.showerror("Поток", str(exc)); return
        f.update({"source": src, "target": dst, "product": self.flow_product.get().strip() or "Материальный поток", "loads": loads})
        self.refresh_all(); self.status.set("Поток обновлён.")

    def delete_flow(self):
        sel = self.flow_tree.selection()
        if not sel: return
        self.project["flows"] = [f for f in self.project["flows"] if f["id"] != sel[0]]
        self.refresh_all(); self.status.set("Поток удалён.")

    def refresh_flow_tree(self):
        if not hasattr(self, "flow_tree"): return
        self.flow_tree.delete(*self.flow_tree.get_children())
        result = analyze(self.project); by_id = {x["id"]: x["name"] for x in self.project["equipment"]}
        for f in result["flow_rows"]:
            self.flow_tree.insert("", "end", iid=f["id"], values=(f["id"], by_id.get(f["source"], f["source"]), by_id.get(f["target"], f["target"]), f["product"], f"{f['loads']:g}", f"{f['distance']:.1f}", f"{f['work']:.1f}"))
        self.flow_summary.configure(text=f"Итого: транспортная работа {result['transport_work']:.1f} груз.-м/смену; условные затраты {result['transport_cost']:.2f} ден. ед./смену.")

    # ---------- equipment ----------
    def refresh_equipment_tree(self):
        if not hasattr(self, "equip_tree"): return
        self.equip_tree.delete(*self.equip_tree.get_children())
        for x in self.project["equipment"]:
            self.equip_tree.insert("", "end", iid=x["id"], values=(x["id"], x["name"], x["category"], f"{x['w']:g}×{x['h']:g}", f"{x['w']*x['h']:.1f}", x["workers"], f"{x['capacity']:g}", x.get("note", "")))

    def on_equip_select(self, event=None):
        sel = self.equip_tree.selection()
        if sel:
            self.selected_id = sel[0]; self.refresh_canvas(); self.refresh_properties()

    def select_equipment_on_plan(self):
        sel = self.equip_tree.selection()
        if not sel: return
        self.selected_id = sel[0]; self.nb.select(self.layout_tab); self.refresh_canvas(); self.refresh_properties()

    def delete_equipment_from_table(self):
        sel = self.equip_tree.selection()
        if sel: self.selected_id = sel[0]; self.delete_selected()

    def add_custom_zone(self):
        name = simpledialog.askstring("Новая зона", "Название зоны:", parent=self.root)
        if not name: return
        try:
            w = simpledialog.askfloat("Новая зона", "Ширина, м:", minvalue=0.5, maxvalue=30, parent=self.root)
            h = simpledialog.askfloat("Новая зона", "Высота, м:", minvalue=0.5, maxvalue=30, parent=self.root)
            if w is None or h is None: return
            cap = simpledialog.askfloat("Новая зона", "Мощность, единиц за смену (0 - не учитывать):", minvalue=0, parent=self.root)
            if cap is None: cap = 0
        except Exception: return
        obj = {"id": self.next_equipment_id(), "kind": "Пользовательская зона", "name": name, "w": w, "h": h, "x": 0.5, "y": 0.5,
               "workers": 0, "capacity": cap, "category": "Производство" if cap > 0 else "Зона", "obstacle": False, "color": "#D9EAD3", "note": "Пользовательская зона проекта"}
        self.project["equipment"].append(obj); self.selected_id = obj["id"]; self.nb.select(self.layout_tab); self.refresh_all()
        self.status.set("Пользовательская зона создана. Переместите её на план и задайте параметры.")

    # ---------- analysis ----------
    def refresh_analysis(self):
        if not hasattr(self, "kpi_text"): return
        r = analyze(self.project)
        lines = [f"Площадь помещения:                 {r['room_area']:.1f} м²",
                 f"Площадь объектов (без проходов):   {r['equipment_area']:.1f} м² ({r['area_ratio']:.1f}% площади помещения)",
                 f"Число объектов / материальных потоков: {len(self.project['equipment'])} / {len(self.project['flows'])}",
                 f"Суммарная интенсивность потоков:   {r['total_flow']:.1f} перемещений/смену",
                 f"Транспортная работа:               {r['transport_work']:.1f} груз.-м/смену",
                 f"Условные транспортные затраты:     {r['transport_cost']:.2f} ден. ед./смену",
                 f"Максимальная расчётная загрузка:   {r['max_util']:.1f}%",
                 f"Геометрические замечания:          {len(r['warnings'])}",
                 "",
                 "Интерпретация: транспортная работа = интенсивность потока × ортогональное расстояние между центрами участков.",
                 "Показатель не учитывает конкретную траекторию обхода препятствий, ширину проходов и встречное движение."]
        self._set_text(self.kpi_text, "\n".join(lines))
        self.capacity_tree.delete(*self.capacity_tree.get_children())
        for i, x in enumerate(r["workcenters"]):
            self.capacity_tree.insert("", "end", values=(x["name"], f"{x['load']:.1f}", f"{x['capacity']:.1f}", f"{x['util']:.1f}%", x["status"]))
        if r["warnings"]:
            warning = "НАЙДЕНЫ ПРОБЛЕМЫ: \n\n" + "\n".join(f"• {x}" for x in r["warnings"])
        else:
            warning = "Геометрических пересечений и выходов за границы не обнаружено.\n\nЭто не означает, что планировка полностью соответствует требованиям промышленной безопасности: ширину эвакуационных путей, пожарные разрывы, санитарные нормы и требования к конкретному оборудованию необходимо проверять отдельно."
        if r["workcenters"]:
            warning += "\n\nЗагрузка рабочих центров:\n" + "\n".join(f"• {x['name']}: {x['util']:.1f}% - {x['status']}" for x in r["workcenters"])
        self._set_text(self.warning_text, warning)

    # ---------- scenarios ----------
    def refresh_scenarios(self):
        if not hasattr(self, "scenario_list"): return
        self.scenario_list.delete(0, "end")
        for s in self.scenarios: self.scenario_list.insert("end", s["name"])

    def save_scenario(self):
        name = simpledialog.askstring("Сохранение варианта", "Название варианта планировки:", parent=self.root)
        if not name: return
        self.scenarios.append({"name": name, "state": copy.deepcopy(self.project)})
        self.refresh_scenarios(); self.scenario_list.selection_clear(0, "end"); self.scenario_list.selection_set("end")
        self.status.set(f"Вариант «{name}» сохранён для сравнения.")

    def compare_scenario(self):
        sel = self.scenario_list.curselection()
        if not sel: messagebox.showinfo("Сравнение", "Выберите сохранённый вариант."); return
        snap = self.scenarios[sel[0]]["state"]
        a = analyze(snap); b = analyze(self.project)
        def delta(key, fmt=".1f"):
            old, new = a[key], b[key]
            return f"{old:{fmt}} → {new:{fmt}} ({new-old:+{fmt}})"
        text = [f"Сравнение с вариантом: {self.scenarios[sel[0]]['name']}", "", "Показатель                              Сохранённый → Текущий (изменение)",
                f"Транспортная работа:                  {delta('transport_work')}",
                f"Транспортные затраты:                 {delta('transport_cost', '.2f')}",
                f"Доля занятой площади:                {delta('area_ratio') } %",
                f"Максимальная загрузка рабочих мест:  {delta('max_util')} %",
                f"Число геометрических замечаний:       {a['warnings'].__len__()} → {b['warnings'].__len__()} ({len(b['warnings'])-len(a['warnings']):+d})", "",
                "Положительным результатом обычно является снижение транспортной работы без возникновения новых геометрических конфликтов и перегрузки рабочих центров.",
                "Сравнение является учебной оценкой, а не нормативной экспертизой проекта."]
        self._set_text(self.scenario_text, "\n".join(text))

    def load_scenario(self):
        sel = self.scenario_list.curselection()
        if not sel: return
        if not messagebox.askyesno("Загрузка варианта", "Заменить текущую планировку выбранным сохранённым вариантом?"): return
        self.project = copy.deepcopy(self.scenarios[sel[0]]["state"]); self.selected_id = None; self.refresh_all()

    def delete_scenario(self):
        sel = self.scenario_list.curselection()
        if not sel: return
        if len(self.scenarios) == 1: messagebox.showinfo("Варианты", "Должен остаться хотя бы один вариант."); return
        del self.scenarios[sel[0]]; self.refresh_scenarios()

    # ---------- file operations ----------
    def new_project(self):
        if not messagebox.askyesno("Новый проект", "Создать новый проект на основе демонстрационной планировки? Несохранённые изменения будут потеряны."): return
        self.project = make_demo_project(); self.scenarios = [{"name": "Исходная планировка", "state": copy.deepcopy(self.project)}]
        self.selected_id = None; self.current_file = None; self.refresh_all()

    def save_project(self):
        path = filedialog.asksaveasfilename(title="Сохранить проект", defaultextension=".json", filetypes=[("Проект планировки", "*.json")], initialfile="production_layout.json")
        if not path: return
        payload = {"version": APP_VERSION, "project": self.project, "scenarios": self.scenarios}
        try:
            with open(path, "w", encoding="utf-8") as f: json.dump(payload, f, ensure_ascii=False, indent=2)
            self.current_file = path; self.status.set(f"Проект сохранён: {os.path.basename(path)}")
        except Exception as exc: messagebox.showerror("Сохранение", str(exc))

    def open_project(self):
        path = filedialog.askopenfilename(title="Открыть проект", filetypes=[("Проект планировки", "*.json"), ("Все файлы", "*.*")])
        if not path: return
        try:
            with open(path, "r", encoding="utf-8") as f: payload = json.load(f)
            project = payload.get("project", payload)
            self._validate_project(project)
            self.project = project
            self.scenarios = payload.get("scenarios") or [{"name": "Открытый вариант", "state": copy.deepcopy(project)}]
            self.current_file = path; self.selected_id = None; self.refresh_all(); self.status.set(f"Открыт проект: {os.path.basename(path)}")
        except Exception as exc: messagebox.showerror("Открытие проекта", f"Не удалось открыть файл: {exc}")

    def _validate_project(self, p):
        if not isinstance(p, dict) or "room" not in p or "equipment" not in p or "flows" not in p: raise ValueError("Файл не содержит структуру проекта.")
        if float(p["room"]["width"]) <= 0 or float(p["room"]["height"]) <= 0: raise ValueError("Некорректные размеры помещения.")
        ids = [x["id"] for x in p["equipment"]]
        if len(ids) != len(set(ids)): raise ValueError("Коды оборудования должны быть уникальными.")
        for x in p["equipment"]:
            for k in ("x", "y", "w", "h", "workers", "capacity"): float(x[k])
            if x["w"] <= 0 or x["h"] <= 0: raise ValueError("Размер объекта должен быть положительным.")
        for f in p["flows"]:
            if f["source"] not in ids or f["target"] not in ids: raise ValueError(f"Поток {f.get('id')} ссылается на отсутствующий объект.")
            if float(f["loads"]) <= 0: raise ValueError("Интенсивность потока должна быть положительной.")

    def export_csv(self):
        path = filedialog.asksaveasfilename(title="Экспорт анализа", defaultextension=".csv", filetypes=[("CSV", "*.csv")], initialfile="layout_analysis.csv")
        if not path: return
        r = analyze(self.project); by_id = {x["id"]: x["name"] for x in self.project["equipment"]}
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f, delimiter=";")
                w.writerow(["Материальные потоки"]); w.writerow(["Код", "Источник", "Получатель", "Поток", "Перемещений/смену", "Расстояние, м", "Транспортная работа"])
                for x in r["flow_rows"]: w.writerow([x["id"], by_id[x["source"]], by_id[x["target"]], x["product"], x["loads"], round(x["distance"], 2), round(x["work"], 2)])
                w.writerow([]); w.writerow(["Загрузка рабочих центров"]); w.writerow(["Участок", "Поток", "Мощность", "Загрузка, %", "Статус"])
                for x in r["workcenters"]: w.writerow([x["name"], x["load"], x["capacity"], round(x["util"], 2), x["status"]])
                w.writerow([]); w.writerow(["Общие показатели", "Значение"])
                w.writerow(["Площадь помещения, м2", r["room_area"]]); w.writerow(["Площадь объектов, м2", r["equipment_area"]]); w.writerow(["Транспортная работа, груз.-м/смену", r["transport_work"]]); w.writerow(["Транспортные затраты, условные ед./смену", r["transport_cost"]])
                w.writerow([]); w.writerow(["Предупреждения"])
                for x in r["warnings"]: w.writerow([x])
            self.status.set(f"CSV-отчёт экспортирован: {os.path.basename(path)}")
        except Exception as exc: messagebox.showerror("Экспорт CSV", str(exc))

    def export_svg(self):
        path = filedialog.asksaveasfilename(title="Экспорт плана в SVG", defaultextension=".svg", filetypes=[("SVG", "*.svg")], initialfile="production_layout.svg")
        if not path: return
        s = 24; margin = 50; room = self.project["room"]; W = int(room["width"]*s+2*margin); H = int(room["height"]*s+2*margin)
        esc = lambda v: str(v).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
        parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">', '<rect width="100%" height="100%" fill="#ffffff"/>',
                 f'<rect x="{margin}" y="{margin}" width="{room["width"]*s}" height="{room["height"]*s}" fill="#fafbfc" stroke="#263746" stroke-width="3"/>']
        for i in range(int(room["width"])+1):
            x = margin+i*s; parts.append(f'<line x1="{x}" y1="{margin}" x2="{x}" y2="{margin+room["height"]*s}" stroke="#e6e9ed"/>')
        for j in range(int(room["height"])+1):
            y = margin+j*s; parts.append(f'<line x1="{margin}" y1="{y}" x2="{margin+room["width"]*s}" y2="{y}" stroke="#e6e9ed"/>')
        by_id = {x["id"]: x for x in self.project["equipment"]}
        parts.append('<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto"><path d="M0,0 L0,6 L7,3 z" fill="#2f75b5"/></marker></defs>')
        if self.flow_var.get():
            for f in self.project["flows"]:
                if f["source"] not in by_id or f["target"] not in by_id: continue
                ax, ay = center(by_id[f["source"]]); bx, by = center(by_id[f["target"]]); x1=margin+ax*s; y1=margin+ay*s; x2=margin+bx*s; y2=margin+by*s; mid=(x1+x2)/2
                parts.append(f'<polyline points="{x1},{y1} {mid},{y1} {mid},{y2} {x2},{y2}" fill="none" stroke="#2f75b5" stroke-width="2" marker-end="url(#arrow)"/>')
        for x in self.project["equipment"]:
            x1=margin+x["x"]*s; y1=margin+x["y"]*s; w=x["w"]*s; h=x["h"]*s
            parts.append(f'<rect x="{x1}" y="{y1}" width="{w}" height="{h}" rx="3" fill="{x.get("color", "#dce6f1")}" stroke="#38536b" stroke-width="1.5"/>')
            parts.append(f'<text x="{x1+w/2}" y="{y1+h/2}" text-anchor="middle" font-family="Arial" font-size="12" fill="#28333c">{esc(x["name"])}</text>')
            parts.append(f'<text x="{x1+4}" y="{y1+h-4}" font-family="Arial" font-size="8" fill="#45515a">{esc(x["id"])} · {x["w"]:g}×{x["h"]:g} м</text>')
        parts.append('</svg>')
        try:
            with open(path, "w", encoding="utf-8") as f: f.write("\n".join(parts))
            self.status.set(f"План экспортирован в SVG: {os.path.basename(path)}")
        except Exception as exc: messagebox.showerror("Экспорт SVG", str(exc))


def main():
    root = tk.Tk()
    try:
        style = ttk.Style(root)
        if "vista" in style.theme_names(): style.theme_use("vista")
        elif "clam" in style.theme_names(): style.theme_use("clam")
    except Exception: pass
    ProductionLayoutApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
